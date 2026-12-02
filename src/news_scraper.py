"""
PSXpert Multi-Publisher Financial News & Announcements Scraper (Issues #1-#6, #8).
- Resilient HTTP fetching with exponential backoff + jitter + failure logging (#8)
- Trafilatura + publisher-specific extraction rejecting URL-slug headlines (#1, #3)
- Separate `published_at` (with precision) and `ingested_at` timestamps (#5)
- Expanded publisher coverage: Dawn Business, Business Recorder, Profit (Pakistan Today),
  Mettis Global, Express Tribune Business, The News Business, and Official PSX Announcements (#4)
- Pre-sentiment financial relevance filtering (#2)
- Canonical URL + date-windowed semantic deduplication (#6)
"""

from __future__ import annotations

import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

try:
    import feedparser
except ImportError:
    feedparser = None

from src.scrapers.article_extractor import (
    extract_article_from_html,
    is_url_slug_headline,
    normalize_timestamp_pkt,
)
from src.scrapers.http_client import DEFAULT_HEADERS, ResilientHTTPClient
from src.sentiment.deduplicator import deduplicate_articles
from src.sentiment.domain_filter import score_financial_relevance
from src.sentiment.entity_matcher import EntityMatcher

logger = logging.getLogger(__name__)

# Expanded Pakistani Financial Publishers (Issue #4)
PUBLISHER_RSS_FEEDS: List[Tuple[str, str]] = [
    ("Dawn Business", "https://www.dawn.com/feeds/business"),
    ("Business Recorder", "https://www.brecorder.com/feeds/latest-news"),
    ("Business Recorder Markets", "https://www.brecorder.com/feeds/markets"),
    ("Profit Pakistan Today", "https://profit.pakistantoday.com.pk/feed/"),
    ("Mettis Global", "https://mettisglobal.news/feed/"),
    ("Express Tribune Business", "https://tribune.com.pk/feed/business"),
    ("The News Business", "https://www.thenews.com.pk/rss/1/3"),
]


class FinancialNewsScraper:
    """Resilient multi-publisher financial news & PSX disclosure collector."""

    def __init__(
        self,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 15,
        max_retries: int = 4,
        failure_log_path: str = "logs/scraper_failures.jsonl",
    ) -> None:
        self.http = ResilientHTTPClient(
            max_retries=max_retries,
            timeout=timeout,
            failure_log_path=failure_log_path,
            headers=headers or DEFAULT_HEADERS,
        )
        self.matcher = EntityMatcher()

    def fetch_and_extract_url(
        self,
        url: str,
        publisher: str,
        rss_headline: Optional[str] = None,
        rss_description: Optional[str] = None,
        rss_published_at: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Fetches full HTML for a single URL and extracts verified editorial fields."""
        resp = self.http.get(url, context={"publisher": publisher})
        html_text = resp.text if resp is not None else ""

        extracted = extract_article_from_html(
            html_text=html_text,
            url=url,
            publisher=publisher,
            rss_headline=rss_headline,
            rss_description=rss_description,
            rss_published_at=rss_published_at,
        )
        if not extracted["is_real_headline"]:
            return None

        combined_text = f"{extracted['headline']}. {extracted['article_text'] or extracted['description']}"
        matched_tickers = self.matcher.extract_companies(combined_text)
        matched_sectors = self.matcher.extract_sectors(combined_text)

        rel = score_financial_relevance(
            headline=extracted["headline"],
            body_text=extracted["article_text"] or extracted["description"],
            url=url,
            matched_tickers=matched_tickers,
        )

        extracted["symbols_mentioned"] = ", ".join(matched_tickers) if matched_tickers else "MARKET_WIDE"
        extracted["relevant_sector_or_market"] = " | ".join(matched_sectors) if matched_sectors else "GENERAL MARKET"
        extracted["is_financial_relevant"] = rel["is_financial_relevant"]
        extracted["relevance_score"] = rel["relevance_score"]
        extracted["source_type"] = "news"
        return extracted

    def fetch_rss_feed(self, publisher: str, feed_url: str, limit: int = 35) -> List[Dict[str, Any]]:
        """Parses an RSS/Atom feed and extracts full HTML bodies concurrently."""
        resp = self.http.get(feed_url, context={"publisher": publisher, "stage": "rss"})
        if resp is None:
            return []

        entries: List[Dict[str, str]] = []
        if feedparser is not None:
            parsed = feedparser.parse(resp.content)
            for e in parsed.entries[:limit]:
                link = (e.get("link") or "").strip()
                if not link:
                    continue
                entries.append(
                    {
                        "url": link,
                        "headline": (e.get("title") or "").strip(),
                        "description": re.sub(r"<[^>]+>", " ", (e.get("summary") or e.get("description") or "")).strip(),
                        "published_at": (e.get("published") or e.get("updated") or "").strip(),
                    }
                )
        else:
            import xml.etree.ElementTree as ET

            try:
                root = ET.fromstring(resp.content)
                channel = root.find("channel")
                items = channel.findall("item") if channel is not None else []
                for item in items[:limit]:
                    link = (item.findtext("link") or "").strip()
                    if not link:
                        continue
                    entries.append(
                        {
                            "url": link,
                            "headline": (item.findtext("title") or "").strip(),
                            "description": re.sub(r"<[^>]+>", " ", (item.findtext("description") or "")).strip(),
                            "published_at": (item.findtext("pubDate") or "").strip(),
                        }
                    )
            except Exception as exc:
                logger.warning("XML parse failed for %s: %s", feed_url, exc)
                return []

        results: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [
                pool.submit(
                    self.fetch_and_extract_url,
                    e["url"],
                    publisher,
                    e["headline"],
                    e["description"],
                    e["published_at"],
                )
                for e in entries
            ]
            for f in as_completed(futs):
                rec = f.result()
                if rec is not None:
                    results.append(rec)
        return results

    def load_psx_official_announcements(
        self,
        csv_path: str = "data/kse100_corporate_announcements.csv",
        min_date: str = "2022-01-01",
        max_rows: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Loads verified official PSX DPS corporate announcements into the unified schema (#4)."""
        if not os.path.exists(csv_path):
            return []

        df = pd.read_csv(csv_path)
        if "posting_date" in df.columns:
            df["posting_date_norm"] = pd.to_datetime(df["posting_date"], errors="coerce")
            df = df[df["posting_date_norm"] >= pd.to_datetime(min_date)]
            df = df.sort_values("posting_date_norm", ascending=False)
        if max_rows:
            df = df.head(max_rows)

        ingested_at = datetime.now(timezone.utc).isoformat()
        records: List[Dict[str, Any]] = []
        for _, row in df.iterrows():
            sym = str(row.get("symbol", "")).strip().upper()
            title = str(row.get("announcement_title") or row.get("title") or "").strip()
            if not sym or not title or len(title) < 4:
                continue
            pub_raw = str(row.get("posting_date", "")).strip()
            pub_norm, prec = normalize_timestamp_pkt(pub_raw)
            cat = str(row.get("category", "Corporate Filing")).strip()
            url = str(row.get("document_url") or row.get("attachment_url") or f"https://dps.psx.com.pk/announcements/{sym}/{row.get('announcement_id', '')}").strip()
            body = f"PSX Official Disclosure [{sym} - {cat}]: {title}"
            records.append(
                {
                    "url": url,
                    "publisher": "PSX Official Announcements",
                    "headline": f"{sym}: {title}",
                    "headline_source": "psx_dps_official",
                    "is_real_headline": True,
                    "description": body,
                    "article_text": body,
                    "body_source": "psx_dps_official",
                    "body_char_count": len(body),
                    "has_full_body": True,
                    "published_at": pub_norm,
                    "timestamp_precision": prec,
                    "ingested_at": ingested_at,
                    "symbols_mentioned": sym,
                    "relevant_sector_or_market": cat,
                    "is_financial_relevant": True,
                    "relevance_score": 5.0,
                    "source_type": "psx_announcement",
                }
            )
        return records

    def refetch_historical_urls(
        self,
        records: List[Dict[str, Any]],
        max_urls: int = 500,
        max_workers: int = 6,
    ) -> List[Dict[str, Any]]:
        """
        Re-fetches actual HTML headlines, descriptions, full body text, and verified
        timestamps for historical news URLs that previously had slug headlines or empty bodies (#1, #3, #5).
        """
        to_fetch = [r for r in records if r.get("url")][:max_urls]
        refetched: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [
                pool.submit(
                    self.fetch_and_extract_url,
                    str(r["url"]),
                    str(r.get("publisher") or r.get("source") or "Unknown"),
                    str(r.get("headline") or ""),
                    str(r.get("summary") or r.get("description") or ""),
                    str(r.get("published_at") or ""),
                )
                for r in to_fetch
            ]
            for f in as_completed(futs):
                rec = f.result()
                if rec is not None:
                    refetched.append(rec)
        return refetched

    def scrape_all_financial_news(
        self,
        limit_per_feed: int = 30,
        include_psx_announcements: bool = True,
        filter_financial_only: bool = True,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Runs the complete multi-publisher collection, filtering, and deduplication pipeline."""
        collected: List[Dict[str, Any]] = []
        by_publisher: Dict[str, int] = {}

        for pub, url in PUBLISHER_RSS_FEEDS:
            items = self.fetch_rss_feed(pub, url, limit=limit_per_feed)
            by_publisher[pub] = len(items)
            collected.extend(items)

        if include_psx_announcements:
            ann_items = self.load_psx_official_announcements(max_rows=500)
            by_publisher["PSX Official Announcements"] = len(ann_items)
            collected.extend(ann_items)

        pre_filter_count = len(collected)
        if filter_financial_only:
            collected = [a for a in collected if a.get("is_financial_relevant")]
        post_filter_count = len(collected)

        deduped, dedup_stats = deduplicate_articles(collected)
        df = pd.DataFrame(deduped) if deduped else pd.DataFrame()

        audit = {
            "collected_by_publisher": by_publisher,
            "pre_filter_count": pre_filter_count,
            "post_financial_filter_count": post_filter_count,
            "filtered_out_non_financial": pre_filter_count - post_filter_count,
            "dedup_stats": dedup_stats,
            "http_stats": dict(self.http.stats),
            "pct_real_headline": round(
                100.0 * sum(1 for a in deduped if a.get("is_real_headline")) / max(1, len(deduped)), 2
            ),
            "pct_full_body": round(
                100.0 * sum(1 for a in deduped if a.get("has_full_body")) / max(1, len(deduped)), 2
            ),
        }
        return df, audit
