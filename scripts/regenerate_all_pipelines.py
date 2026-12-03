"""
End-to-End Pipeline Regeneration & Provenance Manifest Runner (Issue #30).
Ensures datasets, entity links, annotation batches, sentiment features, and
retrained model artifacts stay 100% synchronized with corrected code.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

ROOT_DIR = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_step(cmd: list[str], label: str) -> Dict[str, object]:
    print(f"\n=== [{label}] {' '.join(cmd)} ===")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT_DIR) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT_DIR), env=env)
    if proc.returncode != 0:
        print(proc.stdout[-1500:])
        print(proc.stderr[-1500:])
        raise RuntimeError(f"Step failed ({label}) with exit code {proc.returncode}")
    print(proc.stdout[-1200:])
    return {"step": label, "returncode": proc.returncode}


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate PSXpert datasets, annotation batch, and models (Issue #30)")
    parser.add_argument("--max-historical-refetch", type=int, default=60)
    parser.add_argument("--annotation-size", type=int, default=2000)
    parser.add_argument("--max-symbols", type=int, default=40)
    parser.add_argument("--n-trials", type=int, default=6)
    parser.add_argument("--skip-scrape", action="store_true")
    args = parser.parse_args()

    py = sys.executable
    steps = []

    if not args.skip_scrape:
        steps.append(
            run_step(
                [
                    py,
                    "scripts/refetch_and_clean_news.py",
                    "--max-historical-refetch",
                    str(args.max_historical_refetch),
                    "--limit-per-feed",
                    "25",
                    "--max-psx-announcements",
                    "1500",
                ],
                "Phase 1: News Re-Fetch, Domain Filter & Deduplication",
            )
        )

    steps.append(
        run_step(
            [
                py,
                "scripts/prepare_annotation_batch.py",
                "--target-size",
                str(args.annotation_size),
                "--iaa-size",
                "200",
            ],
            "Phase 2: Stratified Human Annotation Batch & IAA Export",
        )
    )

    steps.append(
        run_step(
            [
                py,
                "scripts/run_full_ablation_and_comparison.py",
                "--max-symbols",
                str(args.max_symbols),
                "--n-trials",
                str(args.n_trials),
            ],
            "Phases 4-6: Whitelisted Features, Purged Multi-Horizon Excess Targets & Booster Comparison",
        )
    )

    tracked_files = [
        Path("data/cleaned/financial_news_v2.csv"),
        Path("data/annotations/psx_sentiment_annotation_batch.csv"),
        Path("data/annotations/psx_sentiment_annotation_batch_labeled.csv"),
        Path("data/annotations/overlap_200_for_iaa.csv"),
        Path("reports/data_quality/news_scraping_audit.json"),
        Path("reports/model_evaluation/finbert_psx_best_evaluation.json"),
        Path("reports/model_evaluation/comprehensive_benchmark_v2.json"),
        Path("artifacts/v2_benchmarks/best_excess_5d_model.joblib"),
    ]
    manifest = {
        "regenerated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_executable": py,
        "steps_completed": steps,
        "artifact_checksums_sha256": {str(p): sha256_file(p) for p in tracked_files},
    }

    out = Path("reports/model_evaluation/regeneration_manifest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"\nSaved synchronization manifest -> {out}")


if __name__ == "__main__":
    main()
