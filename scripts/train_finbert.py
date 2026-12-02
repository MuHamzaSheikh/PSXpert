"""
CLI Runner for PSXpert FinBERT ABSA Training & Event-Grouped Calibration (Phase 3).
Supports:
  - Production run on human-annotated CSV (1,500-3,000 samples):
      python scripts/train_finbert.py --csv data/annotations/psx_sentiment_annotation_batch.csv
  - End-to-end verification harness on the existing 50-sample human gold benchmark:
      python scripts/train_finbert.py --smoke-test-gold50
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.sentiment.benchmark_evaluator import GOLD_BENCHMARK_DATA
from src.sentiment.finbert_calibrator import fit_event_grouped_calibrator
from src.sentiment.finbert_trainer import FinBERTTrainConfig, train_and_select_finbert


def load_training_dataframe(csv_path: str | None, smoke_test_gold50: bool) -> pd.DataFrame:
    if smoke_test_gold50:
        rows = []
        for idx, item in enumerate(GOLD_BENCHMARK_DATA):
            rows.append(
                {
                    "sample_id": f"gold_{item['id']}",
                    "event_group_id": f"gold_evt_{idx}",
                    "published_at": f"2025-{(idx % 12) + 1:02d}-{(idx % 25) + 1:02d}",
                    "target_symbol": item["target_symbol"],
                    "company_name": item["target_symbol"],
                    "entity_context": item["text"],
                    "human_label": item["ground_truth"],
                    "label_source": "human_gold_50",
                }
            )
        return pd.DataFrame(rows)

    if not csv_path or not Path(csv_path).exists():
        raise SystemExit(f"Human-annotated CSV not found: {csv_path}")

    df = pd.read_csv(csv_path, encoding="utf-8-sig", low_memory=False)
    # Guard against Issue #9: reject FinBERT self-generated pseudo-labels
    if "label_source" in df.columns:
        bad = df["label_source"].astype(str).str.lower().str.contains("finbert", na=False)
        if bad.any():
            raise SystemExit(f"Rejected {int(bad.sum())} rows with FinBERT self-generated labels (Issue #9).")

    total_rows = len(df)
    norm_labels = df["human_label"].fillna("").astype(str).str.strip().str.upper()
    irrelevant_count = int((norm_labels == "IRRELEVANT").sum())
    blank_count = int((norm_labels == "").sum())
    df["human_label"] = norm_labels
    df = df[df["human_label"].isin(["POSITIVE", "NEGATIVE", "NEUTRAL"])].copy()
    print(
        f"Loaded {len(df)}/{total_rows} valid 3-class human-labeled rows from {csv_path} "
        f"(excluded {irrelevant_count} IRRELEVANT, {blank_count} blank)."
    )
    if len(df) < 100:
        raise SystemExit(
            f"Only {len(df)} human-labeled rows found in {csv_path}. "
            "Annotate 1,500-3,000 samples (or pass --smoke-test-gold50 for end-to-end verification)."
        )
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & calibrate PSX FinBERT ABSA model")
    parser.add_argument("--csv", default=None, help="Path to human-annotated CSV")
    parser.add_argument("--smoke-test-gold50", action="store_true", help="Verify end-to-end pipeline on 50 gold human samples")
    parser.add_argument("--base-model", default=None, help="Base HuggingFace model ID or local path (default: ProsusAI/finbert)")
    parser.add_argument("--output-dir", default="models/finbert_psx_best")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--freeze-lower-layers", type=int, default=0)
    parser.add_argument("--no-compare-weighted", action="store_true")
    args = parser.parse_args()

    df = load_training_dataframe(args.csv, args.smoke_test_gold50)
    cfg_kwargs = {
        "output_dir": args.output_dir if not args.smoke_test_gold50 else "models/finbert_psx_smoke_test",
        "epochs": 2 if args.smoke_test_gold50 else args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "freeze_lower_layers": 8 if args.smoke_test_gold50 else args.freeze_lower_layers,
    }
    if args.base_model:
        cfg_kwargs["base_model"] = args.base_model
    cfg = FinBERTTrainConfig(**cfg_kwargs)

    result = train_and_select_finbert(df, cfg, compare_weighted_loss=not args.no_compare_weighted)
    cal_report = fit_event_grouped_calibrator(
        result["val_logits"],
        result["val_labels"],
        result["val_groups"],
    )

    out_path = Path(cfg.output_dir) / "calibration_report.json"
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(cal_report, fh, indent=2)

    print("=== FinBERT Training Summary ===")
    print(json.dumps(result["summary"], indent=2))
    print("=== Event-Grouped Calibration Summary ===")
    print(json.dumps(cal_report, indent=2))


if __name__ == "__main__":
    main()
