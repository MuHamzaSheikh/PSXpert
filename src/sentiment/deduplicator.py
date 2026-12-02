"""
Date-Aware Canonical URL & Semantic Deduplicator (Issue #6).
Prevents valid recurring periodic financial headlines (e.g., monthly CPI or SBP
policy decisions on different dates) from being dropped by naive headline hashing.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source", "amp",
}


def canonicalize_url(url: Optional[str]) -> str:
    """Normalizes URLs by removing tracking parameters, fragments, amp suffixes, and trailing slashes."""
    if not url or not isinstance(url, str):
        return ""
    u = url.strip()
    if not u:
        return ""
    parsed = urlparse(u)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = re.sub(r"/amp/?$", "", parsed.path.rstrip("/"))
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    query = urlencode(sorted(query_items))
    return urlunparse((scheme, netloc, path, "", query, ""))


def _parse_pub_date(val: Any) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def deduplicate_articles(
    articles: List[Dict[str, Any]],
    similarity_threshold: float = 0.88,
    date_window_days: int = 3,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Deduplicates articles in 2 stages while preserving recurring news on different dates:
      1. Exact canonical URL deduplication (keeps article with longer body text).
      2. TF-IDF cosine similarity >= `similarity_threshold` ONLY for articles whose
         publication dates are within `+-date_window_days`.

    Also assigns `event_group_id` to retained near-similar clusters (cosine >= 0.72 within
    the same date window) for downstream event-grouped calibration (Issue #16).
    """
    if not articles:
        return [], {"input": 0, "kept": 0, "url_dups": 0, "semantic_dups": 0}

    # Stage 1: Canonical URL dedup (prefer longer body text)
    by_url: Dict[str, Dict[str, Any]] = {}
    no_url_items: List[Dict[str, Any]] = []
    url_dups = 0

    for art in articles:
        rec = dict(art)
        c_url = canonicalize_url(rec.get("url"))
        rec["canonical_url"] = c_url
        if not c_url:
            no_url_items.append(rec)
            continue
        existing = by_url.get(c_url)
        if existing is None:
            by_url[c_url] = rec
        else:
            url_dups += 1
            if len(str(rec.get("article_text") or "")) > len(str(existing.get("article_text") or "")):
                by_url[c_url] = rec

    stage1 = list(by_url.values()) + no_url_items
    if len(stage1) <= 1:
        for idx, rec in enumerate(stage1):
            rec["event_group_id"] = f"evt_{idx}"
        return stage1, {"input": len(articles), "kept": len(stage1), "url_dups": url_dups, "semantic_dups": 0}

    # Stage 2: Date-windowed TF-IDF cosine semantic dedup & event-group assignment
    texts = [
        f"{r.get('headline', '')} {str(r.get('article_text') or r.get('description') or '')[:300]}".strip()
        for r in stage1
    ]
    pub_dates = [_parse_pub_date(r.get("published_at")) for r in stage1]
    body_lens = [len(str(r.get("article_text") or "")) for r in stage1]

    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=20000, sublinear_tf=True)
    tfidf = vec.fit_transform(texts)

    # Sort indices so richer articles are processed first and kept as representatives
    order = sorted(range(len(stage1)), key=lambda i: (-body_lens[i], str(pub_dates[i] or "")))

    kept_indices: List[int] = []
    dropped = set()
    semantic_dups = 0
    event_group_of: Dict[int, str] = {}
    next_group = 0

    for i in order:
        if i in dropped:
            continue
        di = pub_dates[i]
        matched_dup = False
        assigned_group: Optional[str] = None

        if kept_indices:
            # Candidate kept indices within date window (or undated)
            cands = [
                k for k in kept_indices
                if di is None or pub_dates[k] is None or abs((di - pub_dates[k]).days) <= date_window_days
            ]
            if cands:
                sims = (tfidf[i] @ tfidf[cands].T).toarray().ravel()
                best_pos = int(np.argmax(sims))
                best_sim = float(sims[best_pos])
                best_k = cands[best_pos]
                if best_sim >= similarity_threshold:
                    matched_dup = True
                    semantic_dups += 1
                    dropped.add(i)
                elif best_sim >= 0.72:
                    assigned_group = event_group_of.get(best_k)

        if not matched_dup:
            if assigned_group is None:
                assigned_group = f"evt_{next_group}"
                next_group += 1
            event_group_of[i] = assigned_group
            kept_indices.append(i)

    kept_articles: List[Dict[str, Any]] = []
    for i in kept_indices:
        rec = stage1[i]
        rec["event_group_id"] = event_group_of[i]
        kept_articles.append(rec)

    stats = {
        "input": len(articles),
        "kept": len(kept_articles),
        "url_dups": url_dups,
        "semantic_dups": semantic_dups,
    }
    return kept_articles, stats
