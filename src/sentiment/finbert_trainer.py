"""
PSXpert FinBERT Fine-Tuning & Validation Engine (Issues #10, #11, #12, #13, #14).
- Strictly separates Train / Validation / Untouched Test splits (event-grouped & chronological).
- Evaluates validation loss, Macro-F1, Balanced Accuracy, MCC, and per-class recall after every epoch (#11).
- Validation-based early stopping and best checkpoint saving (#12).
- Never uses the test set for checkpointing or hyperparameter selection (#13).
- Compares standard vs class-weighted cross-entropy loss on validation Macro-F1 (#14).
- Formats inputs as Target-Specific ABSA strings `[TARGET: SYMBOL] <context>` (#10).
"""

from __future__ import annotations

import copy
import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    matthews_corrcoef,
    precision_recall_fscore_support,
)
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from src.sentiment.finbert_analyzer import MODEL_NAME, format_target_sentiment_input

logger = logging.getLogger(__name__)

LABEL_TO_ID = {"POSITIVE": 0, "NEGATIVE": 1, "NEUTRAL": 2}
ID_TO_LABEL = {0: "POSITIVE", 1: "NEGATIVE", 2: "NEUTRAL"}


@dataclass
class FinBERTTrainConfig:
    base_model: str = MODEL_NAME
    output_dir: str = "models/finbert_psx_best"
    max_length: int = 256
    batch_size: int = 16
    learning_rate: float = 2e-5
    weight_decay: float = 0.01
    epochs: int = 5
    early_stopping_patience: int = 2
    warmup_ratio: float = 0.1
    seed: int = 42
    use_class_weights: bool = False
    freeze_lower_layers: int = 0


class TargetSentimentDataset(Dataset):
    def __init__(self, texts: List[str], labels: List[int], tokenizer: Any, max_length: int = 256) -> None:
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.texts)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        enc = self.tokenizer(
            self.texts[idx],
            truncation=True,
            max_length=self.max_length,
            padding="max_length",
            return_tensors="pt",
        )
        return {
            "input_ids": enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels": torch.tensor(self.labels[idx], dtype=torch.long),
        }


def compute_classification_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    """Comprehensive evaluation metrics (Issue #29): Macro-F1, Balanced Acc, MCC, per-class recall."""
    labels = [0, 1, 2]
    prec, rec, f1_per, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    return {
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "mcc": round(float(matthews_corrcoef(y_true, y_pred)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "per_class_recall": {ID_TO_LABEL[i]: round(float(rec[i]), 4) for i in labels},
        "per_class_precision": {ID_TO_LABEL[i]: round(float(prec[i]), 4) for i in labels},
        "per_class_f1": {ID_TO_LABEL[i]: round(float(f1_per[i]), 4) for i in labels},
        "per_class_support": {ID_TO_LABEL[i]: int(sup[i]) for i in labels},
    }


def make_leak_free_event_splits(
    df: pd.DataFrame,
    group_col: str = "event_group_id",
    date_col: str = "published_at",
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Creates chronological, event-grouped Train / Validation / Untouched Test splits
    so duplicate/related event coverage never leaks across splits (#13, #16).
    """
    work = df.copy()
    if group_col not in work.columns or work[group_col].isna().all():
        work[group_col] = [f"row_{i}" for i in range(len(work))]

    if date_col in work.columns and work[date_col].notna().any():
        work["_sort_dt"] = pd.to_datetime(work[date_col], format="mixed", utc=True, errors="coerce")
        grp_order = (
            work.groupby(group_col)["_sort_dt"]
            .min()
            .sort_values(na_position="first")
            .index.tolist()
        )
    else:
        grp_order = list(dict.fromkeys(work[group_col].tolist()))

    n_groups = len(grp_order)
    n_test = max(1, int(round(n_groups * test_ratio)))
    n_val = max(1, int(round(n_groups * val_ratio)))
    n_train = max(1, n_groups - n_val - n_test)

    train_groups = set(grp_order[:n_train])
    val_groups = set(grp_order[n_train : n_train + n_val])
    test_groups = set(grp_order[n_train + n_val :])

    assert train_groups.isdisjoint(val_groups)
    assert train_groups.isdisjoint(test_groups)
    assert val_groups.isdisjoint(test_groups)

    drop_cols = ["_sort_dt"] if "_sort_dt" in work.columns else []
    train_df = work[work[group_col].isin(train_groups)].drop(columns=drop_cols).reset_index(drop=True)
    val_df = work[work[group_col].isin(val_groups)].drop(columns=drop_cols).reset_index(drop=True)
    test_df = work[work[group_col].isin(test_groups)].drop(columns=drop_cols).reset_index(drop=True)
    return train_df, val_df, test_df


def compute_class_weights(labels: List[int], num_classes: int = 3) -> torch.Tensor:
    counts = np.bincount(labels, minlength=num_classes).astype(np.float64)
    counts = np.maximum(counts, 1.0)
    total = counts.sum()
    weights = total / (num_classes * counts)
    return torch.tensor(weights, dtype=torch.float32)


def _evaluate_loader(
    model: Any,
    loader: DataLoader,
    criterion: Any,
    device: str,
) -> Tuple[float, Dict[str, Any], np.ndarray, np.ndarray]:
    model.eval()
    total_loss = 0.0
    n_batches = 0
    all_logits: List[np.ndarray] = []
    all_labels: List[np.ndarray] = []

    with torch.no_grad():
        for batch in loader:
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)

            outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            loss = criterion(outputs.logits, labels)
            total_loss += float(loss.item())
            n_batches += 1
            all_logits.append(outputs.logits.cpu().numpy())
            all_labels.append(labels.cpu().numpy())

    logits_arr = np.concatenate(all_logits, axis=0)
    labels_arr = np.concatenate(all_labels, axis=0)
    preds_arr = np.argmax(logits_arr, axis=-1)
    metrics = compute_classification_metrics(labels_arr, preds_arr)
    return round(total_loss / max(1, n_batches), 5), metrics, logits_arr, labels_arr


def _clean_text_field(val: Any) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    s = str(val).strip()
    if s.lower() == "nan":
        return ""
    s = re.sub(r"(?:\.\s*|\s+)nan\s*$", "", s, flags=re.IGNORECASE).strip()
    return s


def _prepare_texts_and_labels(df: pd.DataFrame) -> Tuple[List[str], List[int]]:
    texts: List[str] = []
    labels: List[int] = []
    for _, row in df.iterrows():
        lbl_str = _clean_text_field(row.get("human_label") if pd.notna(row.get("human_label")) else row.get("ground_truth")).upper()
        if lbl_str not in LABEL_TO_ID:
            continue
        sym = _clean_text_field(row.get("target_symbol")).upper() or "KSE100"
        comp = _clean_text_field(row.get("company_name")) or None
        ctx = (
            _clean_text_field(row.get("entity_context"))
            or _clean_text_field(row.get("text"))
            or _clean_text_field(row.get("headline"))
        )
        texts.append(format_target_sentiment_input(sym, ctx, comp))
        labels.append(LABEL_TO_ID[lbl_str])
    return texts, labels


def train_single_finbert_run(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    cfg: FinBERTTrainConfig,
) -> Dict[str, Any]:
    """
    Fine-tunes FinBERT on train_df, evaluates val_df after every epoch, applies
    early stopping, and returns the best validation state dict (NEVER touches test_df).
    """
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    tokenizer = AutoTokenizer.from_pretrained(cfg.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(cfg.base_model, num_labels=3).to(device)
    model.config.id2label = dict(ID_TO_LABEL)
    model.config.label2id = dict(LABEL_TO_ID)

    if cfg.freeze_lower_layers > 0 and hasattr(model, "bert"):
        for layer in model.bert.encoder.layer[: cfg.freeze_lower_layers]:
            for p in layer.parameters():
                p.requires_grad = False

    tr_texts, tr_labels = _prepare_texts_and_labels(train_df)
    va_texts, va_labels = _prepare_texts_and_labels(val_df)

    tr_loader = DataLoader(
        TargetSentimentDataset(tr_texts, tr_labels, tokenizer, cfg.max_length),
        batch_size=cfg.batch_size,
        shuffle=True,
    )
    va_loader = DataLoader(
        TargetSentimentDataset(va_texts, va_labels, tokenizer, cfg.max_length),
        batch_size=cfg.batch_size,
        shuffle=False,
    )

    if cfg.use_class_weights:
        cw = compute_class_weights(tr_labels).to(device)
        criterion = torch.nn.CrossEntropyLoss(weight=cw)
    else:
        criterion = torch.nn.CrossEntropyLoss()

    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=cfg.learning_rate,
        weight_decay=cfg.weight_decay,
    )
    total_steps = max(1, len(tr_loader) * cfg.epochs)
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=int(total_steps * cfg.warmup_ratio),
        num_training_steps=total_steps,
    )

    best_val_f1 = -1.0
    best_val_loss = float("inf")
    best_epoch = 0
    best_state = None
    best_val_logits = None
    best_val_labels = None
    no_improve = 0
    history: List[Dict[str, Any]] = []

    for epoch in range(1, cfg.epochs + 1):
        model.train()
        tr_loss_sum = 0.0
        for batch in tr_loader:
            optimizer.zero_grad()
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)

            outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            loss = criterion(outputs.logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            tr_loss_sum += float(loss.item())

        tr_loss = round(tr_loss_sum / max(1, len(tr_loader)), 5)
        val_loss, val_metrics, val_logits, val_labels_arr = _evaluate_loader(model, va_loader, criterion, device)

        epoch_log = {
            "epoch": epoch,
            "train_loss": tr_loss,
            "val_loss": val_loss,
            **{f"val_{k}": v for k, v in val_metrics.items()},
        }
        history.append(epoch_log)

        improved = (val_metrics["macro_f1"] > best_val_f1 + 1e-4) or (
            abs(val_metrics["macro_f1"] - best_val_f1) <= 1e-4 and val_loss < best_val_loss - 1e-4
        )
        if improved:
            best_val_f1 = val_metrics["macro_f1"]
            best_val_loss = val_loss
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            best_val_logits = val_logits
            best_val_labels = val_labels_arr
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= cfg.early_stopping_patience:
                break

    if best_state is not None:
        model.load_state_dict(best_state)

    return {
        "model": model,
        "tokenizer": tokenizer,
        "device": device,
        "config": asdict(cfg),
        "best_epoch": best_epoch,
        "best_val_macro_f1": best_val_f1,
        "best_val_loss": best_val_loss,
        "history": history,
        "val_logits": best_val_logits,
        "val_labels": best_val_labels,
    }


def train_and_select_finbert(
    df: pd.DataFrame,
    base_cfg: FinBERTTrainConfig,
    compare_weighted_loss: bool = True,
) -> Dict[str, Any]:
    """
    End-to-end strict Train / Val / Untouched Test training routine (#11-#14):
    1. Splits by event group chronologically.
    2. Compares Standard CrossEntropy vs Class-Weighted CrossEntropy on Validation.
    3. Saves the best validation checkpoint to `base_cfg.output_dir`.
    4. Evaluates the locked winner ONCE on the untouched test set.
    """
    train_df, val_df, test_df = make_leak_free_event_splits(df)

    modes = [False, True] if compare_weighted_loss else [base_cfg.use_class_weights]
    runs: Dict[str, Dict[str, Any]] = {}
    for weighted in modes:
        run_cfg = copy.deepcopy(base_cfg)
        run_cfg.use_class_weights = weighted
        key = "weighted_ce" if weighted else "standard_ce"
        runs[key] = train_single_finbert_run(train_df, val_df, run_cfg)

    winner_key = max(runs.keys(), key=lambda k: (runs[k]["best_val_macro_f1"], -runs[k]["best_val_loss"]))
    winner = runs[winner_key]

    out_dir = Path(base_cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    winner["model"].save_pretrained(out_dir)
    winner["tokenizer"].save_pretrained(out_dir)

    # Evaluate LOCKED winner ONCE on untouched test set (#13)
    te_texts, te_labels = _prepare_texts_and_labels(test_df)
    te_loader = DataLoader(
        TargetSentimentDataset(te_texts, te_labels, winner["tokenizer"], base_cfg.max_length),
        batch_size=base_cfg.batch_size,
        shuffle=False,
    )
    te_loss, te_metrics, te_logits, te_labels_arr = _evaluate_loader(
        winner["model"], te_loader, torch.nn.CrossEntropyLoss(), winner["device"]
    )

    summary = {
        "selected_loss_mode": winner_key,
        "split_sizes": {"train": len(train_df), "val": len(val_df), "test": len(test_df)},
        "validation_comparison": {
            k: {
                "best_epoch": v["best_epoch"],
                "best_val_macro_f1": v["best_val_macro_f1"],
                "best_val_loss": v["best_val_loss"],
                "history": v["history"],
            }
            for k, v in runs.items()
        },
        "untouched_test_evaluation": {
            "test_loss": te_loss,
            **te_metrics,
        },
        "checkpoint_dir": str(out_dir),
    }

    with (out_dir / "training_report.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    return {
        "summary": summary,
        "val_logits": winner["val_logits"],
        "val_labels": winner["val_labels"],
        "val_groups": val_df["event_group_id"].tolist() if "event_group_id" in val_df.columns else [f"v_{i}" for i in range(len(val_df))],
        "test_logits": te_logits,
        "test_labels": te_labels_arr,
    }
