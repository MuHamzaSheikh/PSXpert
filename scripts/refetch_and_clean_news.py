"""
Phase 1 Runner: Re-fetches historical news URLs + live multi-publisher feeds +
official PSX announcements, applies financial domain filtering and date-aware
canonical/semantic deduplication, and writes clean corpus + audit report.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.news_scraper import FinancialNewsScraper
from src.sentiment.deduplicator import deduplicate_articles


def load_raw_historical_urls(raw_dir: str = "data/news/news data/raw") -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for fp in sorted(glob.glob(os.path.join(raw_dir, "**", "*.jsonl"), recursive=True)):
        with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if obj.get("url"):
                        records.append(obj)
                except json.JSONDecodeError:
                    continue
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-fetch and clean PSX financial news corpus (Phase 1)")
    parser.add_argument("--max-historical-refetch", type=int, default=200, help="Max historical URLs to re-fetch live")
    parser.add_argument("--limit-per-feed", type=int, default=30, help="Max items per live publisher RSS feed")
    parser.add_argument("--max-psx-announcements", type=int, default=1500, help="Max recent PSX official announcements")
    parser.add_argument("--out-parquet", default="data/cleaned/financial_news_v2.parquet")
    parser.add_argument("--out-csv", default="data/cleaned/financial_news_v2.csv")
    parser.add_argument("--audit-json", default="reports/data_quality/news_scraping_audit.json")
    args = parser.parse_args()

    scraper = FinancialNewsScraper()

    print("1. Scraping live multi-publisher RSS feeds + full article bodies...")
    live_df, live_audit = scraper.scrape_all_financial_news(
        limit_per_feed=args.limit_per_feed,
        include_psx_announcements=False,
        filter_financial_only=False,
    )
    live_records = live_df.to_dict(orient="records") if not live_df.empty else []

    print(f"2. Loading historical URLs and re-fetching up to {args.max_historical_refetch} articles...")
    raw_hist = load_raw_historical_urls()
    refetched_hist = scraper.refetch_historical_urls(raw_hist, max_urls=args.max_historical_refetch)

    print(f"3. Loading official PSX DPS corporate announcements (up to {args.max_psx_announcements})...")
    psx_ann = scraper.load_psx_official_announcements(max_rows=args.max_psx_announcements)

    all_records = live_records + refetched_hist + psx_ann
    pre_filter = len(all_records)
    relevant_records = [r for r in all_records if r.get("is_financial_relevant")]
    deduped, dedup_stats = deduplicate_articles(relevant_records)

    out_df = pd.DataFrame(deduped)
    Path(args.out_parquet).parent.mkdir(parents=True, exist_ok=True)
    Path(args.audit_json).parent.mkdir(parents=True, exist_ok=True)

    if not out_df.empty:
        out_df.to_csv(args.out_csv, index=False, encoding="utf-8")
        try:
            out_df.to_parquet(args.out_parquet, index=False)
        except Exception as exc:
            print(f"Warning: parquet export skipped ({exc})")

    audit = {
        "raw_historical_urls_available": len(raw_hist),
        "historical_refetched_success": len(refetched_hist),
        "live_feed_audit": live_audit,
        "psx_announcements_loaded": len(psx_ann),
        "combined_pre_filter": pre_filter,
        "post_financial_filter": len(relevant_records),
        "non_financial_filtered_out": pre_filter - len(relevant_records),
        "dedup_stats": dedup_stats,
        "final_corpus_rows": len(out_df),
        "pct_real_headlines": round(100.0 * sum(1 for r in deduped if r.get("is_real_headline")) / max(1, len(deduped)), 2),
        "pct_full_body": round(100.0 * sum(1 for r in deduped if r.get("has_full_body")) / max(1, len(deduped)), 2),
        "timestamp_precision_counts": out_df["timestamp_precision"].value_counts().to_dict() if not out_df.empty else {},
        "publisher_counts": out_df["publisher"].value_counts().to_dict() if not out_df.empty else {},
        "http_stats": dict(scraper.http.stats),
    }

    with open(args.audit_json, "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=2)

    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
