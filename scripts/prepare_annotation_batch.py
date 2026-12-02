"""
Stratified Human Annotation Batch Generator (Issue #9).
Samples 1,500-3,000 target-specific (article, company) pairs stratified across
sectors, publishers, and years — strictly excluding FinBERT pseudo-labels — and
exports a 200-sample dual-annotator overlap batch for Cohen's Kappa IAA verification.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.sentiment.deduplicator import deduplicate_articles
from src.sentiment.domain_filter import score_financial_relevance
from src.sentiment.entity_matcher import EntityMatcher


def load_candidate_corpus(primary_csv: str, fallback_csv: str, announcements_csv: str) -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    for p in (primary_csv, fallback_csv):
        if os.path.exists(p):
            df = pd.read_csv(p, low_memory=False)
            if not df.empty:
                frames.append(df)

    if os.path.exists(announcements_csv):
        ann = pd.read_csv(announcements_csv, low_memory=False)
        if not ann.empty:
            title_col = "announcement_title" if "announcement_title" in ann.columns else "title"
            ann_sub = ann.head(1500)
            ann_norm = pd.DataFrame(
                {
                    "url": ann_sub["document_url"].fillna("") if "document_url" in ann_sub.columns else "",
                    "publisher": "PSX Official Announcements",
                    "published_at": ann_sub["posting_date"].astype(str) if "posting_date" in ann_sub.columns else "",
                    "headline": ann_sub["symbol"].astype(str) + ": " + ann_sub[title_col].astype(str),
                    "article_text": "PSX Official Disclosure ["
                    + ann_sub["symbol"].astype(str)
                    + " - "
                    + (ann_sub["category"].astype(str) if "category" in ann_sub.columns else "Filing")
                    + "]: "
                    + ann_sub[title_col].astype(str),
                    "target_symbol_hint": ann_sub["symbol"].astype(str).str.upper(),
                }
            )
            frames.append(ann_norm)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def build_annotation_rows(df: pd.DataFrame, target_size: int = 2000, seed: int = 42) -> pd.DataFrame:
    matcher = EntityMatcher()
    rng = np.random.default_rng(seed)

    records: List[Dict[str, Any]] = []
    for idx, row in df.iterrows():
        headline = str(row.get("headline") or "").strip()
        body = str(row.get("article_text") or row.get("summary") or row.get("description") or "").strip()
        url = str(row.get("url") or "").strip()
        raw_pub = row.get("publisher")
        if pd.isna(raw_pub) or not str(raw_pub).strip():
            raw_pub = row.get("source")
        pub = str(raw_pub).strip() if (pd.notna(raw_pub) and str(raw_pub).strip()) else "Unknown"
        pub_at = str(row.get("published_at") or "").strip()
        if len(headline) < 12:
            continue

        hint_sym = str(row.get("target_symbol_hint") or "").strip().upper()
        full_text = f"{headline}. {body}".strip() if body else headline
        syms = [hint_sym] if hint_sym and hint_sym != "NAN" else matcher.extract_companies(full_text)
        rel = score_financial_relevance(headline=headline, body_text=body, url=url, matched_tickers=syms)
        if not rel["is_financial_relevant"]:
            continue

        if not syms:
            syms = ["KSE100"]

        contexts = matcher.extract_entity_contexts(full_text, syms[:2])
        sectors = matcher.extract_sectors(full_text)
        primary_sector = sectors[0] if sectors else matcher.company_sectors.get(syms[0], "MACRO / GENERAL")
        year = pub_at[:4] if len(pub_at) >= 4 and pub_at[:4].isdigit() else "unknown"

        for sym in syms[:2]:
            records.append(
                {
                    "sample_id": f"ann_{idx}_{sym}",
                    "url": url,
                    "publisher": pub,
                    "published_at": pub_at,
                    "year": year,
                    "primary_sector": primary_sector,
                    "target_symbol": sym,
                    "company_name": matcher.get_company_name(sym),
                    "headline": headline,
                    "entity_context": contexts.get(sym, full_text[:500]),
                    "relevance_score": rel["relevance_score"],
                    "human_label": "",
                    "annotator_id": "",
                    "notes": "",
                }
            )

    deduped, _ = deduplicate_articles(records)
    cand_df = pd.DataFrame(deduped)
    if cand_df.empty:
        return cand_df

    # Stratified sampling across (primary_sector, publisher)
    cand_df["strata"] = cand_df["primary_sector"].astype(str) + " | " + cand_df["publisher"].astype(str)
    n_want = min(target_size, len(cand_df))
    strata_counts = cand_df["strata"].value_counts()
    sampled_parts: List[pd.DataFrame] = []

    for stratum, cnt in strata_counts.items():
        grp = cand_df[cand_df["strata"] == stratum]
        quota = max(1, int(round((cnt / len(cand_df)) * n_want)))
        take = min(len(grp), quota)
        chosen_idx = rng.choice(grp.index.to_numpy(), size=take, replace=False)
        sampled_parts.append(cand_df.loc[chosen_idx])

    sampled = pd.concat(sampled_parts, ignore_index=True).drop(columns=["strata"])
    if len(sampled) > n_want:
        sampled = sampled.sample(n=n_want, random_state=seed).reset_index(drop=True)
    return sampled


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare stratified human annotation batch (Issue #9)")
    parser.add_argument("--primary-csv", default="data/cleaned/financial_news_v2.csv")
    parser.add_argument("--fallback-csv", default="data/news/news data/processed/master_news_corpus_complete.csv")
    parser.add_argument("--announcements-csv", default="data/kse100_corporate_announcements.csv")
    parser.add_argument("--target-size", type=int, default=2000)
    parser.add_argument("--iaa-size", type=int, default=200)
    parser.add_argument("--out-dir", default="data/annotations")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df_raw = load_candidate_corpus(args.primary_csv, args.fallback_csv, args.announcements_csv)
    if df_raw.empty:
        raise SystemExit("No candidate news corpus found to build annotation batch.")

    sampled = build_annotation_rows(df_raw, target_size=args.target_size)
    batch_path = out_dir / "psx_sentiment_annotation_batch.csv"
    sampled.to_csv(batch_path, index=False, encoding="utf-8")

    iaa_n = min(args.iaa_size, len(sampled))
    iaa_df = sampled.sample(n=iaa_n, random_state=42).reset_index(drop=True)
    iaa_path = out_dir / "overlap_200_for_iaa.csv"
    iaa_df.to_csv(iaa_path, index=False, encoding="utf-8")

    print(f"Exported {len(sampled)} unlabeled stratified samples -> {batch_path}")
    print(f"Exported {len(iaa_df)} IAA overlap samples -> {iaa_path}")
    print("Publisher breakdown:", sampled["publisher"].value_counts().head(8).to_dict())
    print("Sector breakdown:", sampled["primary_sector"].value_counts().head(8).to_dict())


if __name__ == "__main__":
    main()
