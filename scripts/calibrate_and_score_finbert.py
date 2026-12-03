"""
Post-Training Calibration, PSX Gold-50 Evaluation & News Corpus Scoring
for the fine-tuned PSX FinBERT ABSA checkpoint (`models/finbert_psx_best`).

1. Runs strictly Validation-only Event-Grouped Temperature Scaling (Issue #16)
   and reports before/after Log-Loss, ECE, and Brier on both Val OOF and Untouched Test.
2. Evaluates `models/finbert_psx_best` vs Lexicon Baseline on the 50-sample PSX Gold Benchmark.
3. Scores `data/cleaned/financial_news_v2.csv` using target-conditioned ABSA inference.
4. Persists a git-tracked evaluation summary to `reports/model_evaluation/finbert_psx_best_evaluation.json`.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import log_loss
from torch.utils.data import DataLoader

from scripts.train_finbert import load_training_dataframe
from src.sentiment.benchmark_evaluator import GOLD_BENCHMARK_DATA
from src.sentiment.finbert_analyzer import FinBERTAnalyzer, format_target_sentiment_input
from src.sentiment.finbert_calibrator import (
    _softmax,
    compute_ece,
    compute_multiclass_brier,
    fit_event_grouped_calibrator,
)
from src.sentiment.finbert_trainer import (
    LABEL_TO_ID,
    TargetSentimentDataset,
    _prepare_texts_and_labels,
    compute_classification_metrics,
    make_leak_free_event_splits,
)
from src.sentiment.lexicon_baseline import LexiconFinancialAnalyzer

MODEL_DIR = Path("models/finbert_psx_best")
LABELED_CSV = Path("data/annotations/psx_sentiment_annotation_batch_labeled.csv")
NEWS_V2_CSV = Path("data/cleaned/financial_news_v2.csv")
REPORT_OUT = Path("reports/model_evaluation/finbert_psx_best_evaluation.json")


def collect_logits(analyzer: FinBERTAnalyzer, texts: List[str], batch_size: int = 32, max_length: int = 256) -> np.ndarray:
    ds = TargetSentimentDataset(texts, [0] * len(texts), analyzer.tokenizer, max_length=max_length)
    loader = DataLoader(ds, batch_size=batch_size, shuffle=False)
    all_logits: List[np.ndarray] = []
    analyzer.model.eval()
    with torch.no_grad():
        for batch in loader:
            out = analyzer.model(
                input_ids=batch["input_ids"].to(analyzer.device),
                attention_mask=batch["attention_mask"].to(analyzer.device),
            )
            all_logits.append(out.logits.cpu().numpy())
    return np.concatenate(all_logits, axis=0)


def main() -> None:
    if not (MODEL_DIR / "config.json").exists():
        raise SystemExit(f"Fine-tuned checkpoint not found at {MODEL_DIR}")

    print(f"Loading fine-tuned FinBERT checkpoint from {MODEL_DIR} ...")
    analyzer = FinBERTAnalyzer(model_name_or_path=str(MODEL_DIR), temperature=1.0)

    # 1. Strictly Validation-only Event-Grouped Calibration + Untouched Test Evaluation
    df = load_training_dataframe(str(LABELED_CSV), smoke_test_gold50=False)
    _, val_df, test_df = make_leak_free_event_splits(df)

    val_texts, val_labels = _prepare_texts_and_labels(val_df)
    te_texts, te_labels = _prepare_texts_and_labels(test_df)
    val_groups = val_df["event_group_id"].astype(str).tolist()

    print(f"Collecting logits on Validation ({len(val_texts)}) and Untouched Test ({len(te_texts)}) ...")
    val_logits = collect_logits(analyzer, val_texts)
    te_logits = collect_logits(analyzer, te_texts)

    cal_report = fit_event_grouped_calibrator(
        val_logits=val_logits,
        val_labels=np.asarray(val_labels),
        event_groups=val_groups,
    )
    selected_temp = float(cal_report["selected_temperature"])

    # Evaluate calibrated vs raw probabilities ONCE on untouched Test split
    te_y = np.asarray(te_labels)
    te_raw_probs = _softmax(te_logits, 1.0)
    te_cal_probs = _softmax(te_logits, selected_temp)
    te_preds = np.argmax(te_cal_probs, axis=-1)
    te_cls_metrics = compute_classification_metrics(te_y, te_preds)
    cal_report["untouched_test_calibration"] = {
        "temperature_applied": selected_temp,
        "raw_log_loss": round(float(log_loss(te_y, te_raw_probs, labels=[0, 1, 2])), 5),
        "cal_log_loss": round(float(log_loss(te_y, te_cal_probs, labels=[0, 1, 2])), 5),
        "raw_ece": compute_ece(te_raw_probs, te_y),
        "cal_ece": compute_ece(te_cal_probs, te_y),
        "raw_brier": compute_multiclass_brier(te_raw_probs, te_y),
        "cal_brier": compute_multiclass_brier(te_cal_probs, te_y),
    }

    (MODEL_DIR / "calibration_report.json").write_text(json.dumps(cal_report, indent=2), encoding="utf-8")
    analyzer.temperature = selected_temp
    print(f"Saved updated calibration_report.json -> selected_temperature={selected_temp}")
    print("Test Calibration:", json.dumps(cal_report["untouched_test_calibration"], indent=2))

    # 2. Evaluate on 50-Sample PSX Gold Benchmark (Target-Specific ABSA)
    gold_texts = [
        format_target_sentiment_input(item["target_symbol"], item["text"], item["target_symbol"])
        for item in GOLD_BENCHMARK_DATA
    ]
    gold_y = np.asarray([LABEL_TO_ID[item["ground_truth"].upper()] for item in GOLD_BENCHMARK_DATA])
    gold_preds_rec = analyzer.analyze_batch(gold_texts, batch_size=16)
    gold_y_pred = np.asarray([LABEL_TO_ID[r["sentiment_label"]] for r in gold_preds_rec])
    gold_finbert_metrics = compute_classification_metrics(gold_y, gold_y_pred)

    lex = LexiconFinancialAnalyzer()
    lex_y_pred = np.asarray([LABEL_TO_ID[lex.analyze(item["text"])["sentiment_label"]] for item in GOLD_BENCHMARK_DATA])
    gold_lex_metrics = compute_classification_metrics(gold_y, lex_y_pred)

    print("Gold-50 FinBERT (Fine-Tuned PSX):", json.dumps(gold_finbert_metrics, indent=2))
    print("Gold-50 Lexicon Baseline:", json.dumps(gold_lex_metrics, indent=2))

    # 3. Score data/cleaned/financial_news_v2.csv with fine-tuned calibrated FinBERT
    scored_news_summary: Dict[str, Any] = {"scored_rows": 0}
    if NEWS_V2_CSV.exists():
        ndf = pd.read_csv(NEWS_V2_CSV, low_memory=False)
        formatted_news: List[str] = []
        for _, row in ndf.iterrows():
            syms = str(row.get("symbols_mentioned") or "").strip()
            primary_sym = syms.split(",")[0].strip().upper() if syms and syms.lower() != "nan" else "KSE100"
            headline = str(row.get("headline") or "").strip()
            body = str(row.get("article_text") or row.get("description") or "").strip()
            if body.lower() == "nan":
                body = ""
            ctx = f"{headline}. {body[:500]}".strip()
            formatted_news.append(format_target_sentiment_input(primary_sym, ctx))

        news_preds = analyzer.analyze_batch(formatted_news, batch_size=16)
        ndf["sentiment_label"] = [p["sentiment_label"] for p in news_preds]
        ndf["sentiment_score"] = [p["sentiment_score"] for p in news_preds]
        ndf["confidence"] = [p["confidence"] for p in news_preds]
        ndf["positive_score"] = [p["positive_score"] for p in news_preds]
        ndf["negative_score"] = [p["negative_score"] for p in news_preds]
        ndf["neutral_score"] = [p["neutral_score"] for p in news_preds]
        ndf["sentiment_model"] = "finbert_psx_best"
        ndf.to_csv(NEWS_V2_CSV, index=False, encoding="utf-8")

        scored_news_summary = {
            "scored_rows": int(len(ndf)),
            "label_distribution": ndf["sentiment_label"].value_counts().to_dict(),
            "mean_sentiment_score": round(float(ndf["sentiment_score"].mean()), 4),
            "mean_confidence": round(float(ndf["confidence"].mean()), 4),
        }
        print("Scored financial_news_v2.csv:", json.dumps(scored_news_summary, indent=2))

    # 4. Persist consolidated git-tracked FinBERT evaluation report
    training_report = {}
    tr_path = MODEL_DIR / "training_report.json"
    if tr_path.exists():
        training_report = json.loads(tr_path.read_text(encoding="utf-8"))

    consolidated = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_dir": str(MODEL_DIR),
        "training_summary": training_report,
        "calibration_summary": cal_report,
        "untouched_test_classification_verified": te_cls_metrics,
        "gold_50_benchmark": {
            "finbert_psx_best": gold_finbert_metrics,
            "lexicon_baseline": gold_lex_metrics,
        },
        "scored_news_v2_summary": scored_news_summary,
    }
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps(consolidated, indent=2), encoding="utf-8")
    print(f"Saved consolidated FinBERT evaluation report -> {REPORT_OUT}")


if __name__ == "__main__":
    main()
