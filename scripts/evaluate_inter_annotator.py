"""
Inter-Annotator Agreement (IAA) Evaluator (Issue #9).
Computes Cohen's Kappa, raw percent agreement, confusion matrix, and exports
disagreement samples for adjudication between two independent human annotators.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

VALID_LABELS = ["POSITIVE", "NEGATIVE", "NEUTRAL", "IRRELEVANT"]


def evaluate_agreement(df_a: pd.DataFrame, df_b: pd.DataFrame, id_col: str = "sample_id") -> Dict[str, Any]:
    a = df_a[[id_col, "human_label", "headline", "target_symbol"]].rename(columns={"human_label": "label_a"})
    b = df_b[[id_col, "human_label"]].rename(columns={"human_label": "label_b"})
    merged = a.merge(b, on=id_col, how="inner")
    merged["label_a"] = merged["label_a"].fillna("").astype(str).str.strip().str.upper()
    merged["label_b"] = merged["label_b"].fillna("").astype(str).str.strip().str.upper()
    valid = merged[merged["label_a"].isin(VALID_LABELS) & merged["label_b"].isin(VALID_LABELS)].copy()

    if valid.empty:
        return {"paired_samples": 0, "cohen_kappa": None, "percent_agreement": 0.0, "disagreements": []}

    kappa = float(cohen_kappa_score(valid["label_a"], valid["label_b"]))
    pct_agree = float((valid["label_a"] == valid["label_b"]).mean() * 100.0)
    labels_present = [l for l in VALID_LABELS if l in set(valid["label_a"]) | set(valid["label_b"])]
    cm = confusion_matrix(valid["label_a"], valid["label_b"], labels=labels_present).tolist()
    disagreements = valid[valid["label_a"] != valid["label_b"]]

    return {
        "paired_samples": int(len(valid)),
        "cohen_kappa": round(kappa, 4),
        "percent_agreement": round(pct_agree, 2),
        "meets_quality_gate_kappa_0_75": kappa >= 0.75,
        "labels": labels_present,
        "confusion_matrix": cm,
        "disagreement_count": int(len(disagreements)),
        "disagreements_df": disagreements,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Cohen's Kappa IAA between two annotation CSVs")
    parser.add_argument("--file-a", required=True)
    parser.add_argument("--file-b", required=True)
    parser.add_argument("--out-disagreements", default="data/annotations/disagreements_to_adjudicate.csv")
    args = parser.parse_args()

    res = evaluate_agreement(pd.read_csv(args.file_a), pd.read_csv(args.file_b))
    dis_df = res.pop("disagreements_df", None)
    if isinstance(dis_df, pd.DataFrame) and not dis_df.empty:
        Path(args.out_disagreements).parent.mkdir(parents=True, exist_ok=True)
        dis_df.to_csv(args.out_disagreements, index=False, encoding="utf-8")
        print(f"Exported {len(dis_df)} disagreements -> {args.out_disagreements}")

    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
