"""
Unified Article Extractor (Issues #1, #3, #5).
Extracts real HTML headlines, descriptions, full article bodies, and verified
publication timestamps using Trafilatura with publisher-specific BeautifulSoup
fallbacks. Strictly rejects URL-slug headline reconstruction and separates
`published_at` (with precision metadata) from `ingested_at`.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from zoneinfo import ZoneInfo

try:
    import trafilatura
except ImportError:
    trafilatura = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

PKT_TZ = ZoneInfo("Asia/Karachi")

# Boilerplate phrases stripped from publisher paragraphs
_BOILERPLATE_SUBSTRINGS = (
    "subscribing is the best way",
    "follow us on",
    "copyright ©",
    "all rights reserved",
    "read more:",
    "also read:",
    "advertisement",
)

_PUBLISHER_BODY_SELECTORS: Dict[str, Tuple[str, ...]] = {
    "dawn": ("div.story__content", "article"),
    "business recorder": ("div.story__content", "div.article-content", "article"),
    "profit": ("div.td-post-content", "div.entry-content", "article"),
    "mettis": ("div.entry-content", "div.post-content", "article"),
    "tribune": ("span.story-text", "div.story-content", "article"),
    "the news": ("div.story-detail", "article"),
}


def is_url_slug_headline(headline: str, url: str = "") -> bool:
    """Detects headlines reconstructed from URL slugs rather than real editorial titles."""
    h = (headline or "").strip()
    if not h or len(h) < 8:
        return True
    if url:
        slug_part = url.rstrip("/").split("/")[-1]
        slug_clean = re.sub(r"[-_]+", " ", re.sub(r"\.\w+$", "", slug_part)).strip().lower()
        h_clean = re.sub(r"[^\w\s]", "", h).strip().lower()
        if slug_clean and len(slug_clean) >= 12 and h_clean == slug_clean:
            # Real headlines almost always contain mixed case or punctuation; exact lowercase/title match to slug with no punctuation is suspicious
            if h == h.lower() or (h == slug_clean.title() and not re.search(r"[:,.'\"?!$%]", h)):
                return True
    return False


def normalize_timestamp_pkt(raw_value: Optional[str]) -> Tuple[Optional[str], str]:
    """
    Parses a publication timestamp into ISO-8601 Asia/Karachi (PKT) string and
    classifies its precision: `exact_datetime`, `date_only`, or `missing`.
    """
    if not raw_value or not isinstance(raw_value, str):
        return None, "missing"

    s = raw_value.strip()
    if not s or s.lower() in {"nan", "none", "null", "nat"}:
        return None, "missing"

    # Check if date-only pattern (e.g. '2026-10-13' or '2026-10-13 00:00:00' / '2026-10-13T00:00:00')
    date_only_match = re.match(r"^(\d{4}-\d{2}-\d{2})(?:[T\s]00:00:00(?:\.0+)?(?:Z|[+-]\d{2}:?\d{2})?)?$", s)
    if date_only_match:
        return date_only_match.group(1), "date_only"

    # Try ISO-8601 first
    iso_candidate = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=PKT_TZ)
        else:
            dt = dt.astimezone(PKT_TZ)
        return dt.isoformat(), "exact_datetime"
    except ValueError:
        pass

    # Fallback: email.utils RFC-2822 (RSS pubDate)
    try:
        from email.utils import parsedate_to_datetime

        dt = parsedate_to_datetime(s)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=PKT_TZ)
            else:
                dt = dt.astimezone(PKT_TZ)
            return dt.isoformat(), "exact_datetime"
    except Exception:
        pass

    # Fallback: common date-only strings
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d"), "date_only"
        except ValueError:
            continue

    return None, "missing"


def _extract_json_ld_metadata(soup: Any) -> Dict[str, Optional[str]]:
    meta: Dict[str, Optional[str]] = {"headline": None, "description": None, "published_at": None}
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for obj in items:
            if not isinstance(obj, dict):
                continue
            graph = obj.get("@graph")
            candidates = graph if isinstance(graph, list) else [obj]
            for c in candidates:
                if not isinstance(c, dict):
                    continue
                if not meta["headline"] and c.get("headline"):
                    meta["headline"] = str(c["headline"]).strip()
                if not meta["description"] and c.get("description"):
                    meta["description"] = str(c["description"]).strip()
                if not meta["published_at"] and c.get("datePublished"):
                    meta["published_at"] = str(c["datePublished"]).strip()
    return meta


def _extract_bs4_fallback(html_text: str, publisher: str) -> Dict[str, Optional[str]]:
    if BeautifulSoup is None or not html_text:
        return {
            "headline": None,
            "headline_source": "missing",
            "description": None,
            "body_text": "",
            "published_at_raw": None,
        }

    soup = BeautifulSoup(html_text, "html.parser")
    ld = _extract_json_ld_metadata(soup)

    headline = None
    headline_source = "missing"
    h1 = soup.find("h1")
    if h1 and len(h1.get_text(strip=True)) >= 10:
        headline = h1.get_text(" ", strip=True)
        headline_source = "html_h1"
    elif ld["headline"] and len(ld["headline"]) >= 10:
        headline = ld["headline"]
        headline_source = "json_ld"
    else:
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            headline = str(og_title["content"]).strip()
            headline_source = "meta_og"

    description = ld["description"]
    if not description:
        meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
        if meta_desc and meta_desc.get("content"):
            description = str(meta_desc["content"]).strip()

    pub_raw = ld["published_at"]
    if not pub_raw:
        for prop in ("article:published_time", "og:published_time", "pubdate"):
            m = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            if m and m.get("content"):
                pub_raw = str(m["content"]).strip()
                break
    if not pub_raw:
        t_tag = soup.find("time")
        if t_tag:
            pub_raw = (t_tag.get("datetime") or t_tag.get_text(strip=True) or "").strip() or None

    # Publisher-specific container lookup
    pub_key = (publisher or "").lower()
    selectors = ()
    for k, sels in _PUBLISHER_BODY_SELECTORS.items():
        if k in pub_key:
            selectors = sels
            break

    container = None
    for sel in selectors:
        container = soup.select_one(sel)
        if container is not None:
            break
    if container is None:
        container = soup.find("article") or soup

    paras = []
    for p in container.find_all("p"):
        if p.find_parent(["aside", "footer", "header", "nav"]):
            continue
        txt = p.get_text(" ", strip=True)
        if len(txt) < 30:
            continue
        low = txt.lower()
        if any(bp in low for bp in _BOILERPLATE_SUBSTRINGS):
            continue
        paras.append(txt)

    return {
        "headline": headline,
        "headline_source": headline_source,
        "description": description,
        "body_text": "\n\n".join(paras),
        "published_at_raw": pub_raw,
    }


def extract_article_from_html(
    html_text: str,
    url: str,
    publisher: str = "",
    rss_headline: Optional[str] = None,
    rss_description: Optional[str] = None,
    rss_published_at: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Extracts structured article fields using Trafilatura + BeautifulSoup fallback.
    Separates `published_at` (with precision) from `ingested_at`.
    """
    ingested_at = datetime.now(timezone.utc).isoformat()
    traf_headline: Optional[str] = None
    traf_desc: Optional[str] = None
    traf_body: str = ""
    traf_date: Optional[str] = None

    if trafilatura is not None and html_text:
        try:
            raw_json = trafilatura.extract(
                html_text,
                url=url,
                output_format="json",
                with_metadata=True,
                include_comments=False,
                include_tables=False,
                favor_precision=True,
            )
            if raw_json:
                parsed = json.loads(raw_json)
                traf_headline = (parsed.get("title") or "").strip() or None
                traf_desc = (parsed.get("excerpt") or parsed.get("description") or "").strip() or None
                traf_body = (parsed.get("text") or "").strip()
                traf_date = (parsed.get("date") or "").strip() or None
        except Exception:
            pass

    bs = _extract_bs4_fallback(html_text, publisher)

    # Headline precedence: BS4 H1/JSON-LD -> Trafilatura title -> RSS editorial title (never URL slug)
    headline = None
    headline_source = "missing"
    for cand, src in (
        (bs["headline"], bs["headline_source"]),
        (traf_headline, "trafilatura_title"),
        (rss_headline, "rss_title"),
    ):
        if cand and not is_url_slug_headline(cand, url):
            headline = cand.strip()
            headline_source = src or "unknown"
            break

    # Body precedence: longest clean extraction between Trafilatura and BS4 publisher fallback
    body_text = traf_body if len(traf_body) >= len(bs["body_text"] or "") else (bs["body_text"] or "")
    body_source = "trafilatura" if (body_text and body_text == traf_body) else ("bs4_publisher" if body_text else "missing")

    description = bs["description"] or traf_desc or (rss_description or "").strip()
    if not description and body_text:
        description = body_text.split("\n")[0][:320].strip()

    # Timestamp precedence: exact datetime from HTML JSON-LD/meta -> RSS pubDate -> Trafilatura date
    published_at: Optional[str] = None
    timestamp_precision = "missing"
    for raw_ts in (bs["published_at_raw"], rss_published_at, traf_date):
        norm_ts, prec = normalize_timestamp_pkt(raw_ts)
        if prec == "exact_datetime":
            published_at, timestamp_precision = norm_ts, prec
            break
        if prec == "date_only" and published_at is None:
            published_at, timestamp_precision = norm_ts, prec

    return {
        "url": url,
        "publisher": publisher,
        "headline": headline or "",
        "headline_source": headline_source,
        "is_real_headline": bool(headline and headline_source != "missing"),
        "description": description,
        "article_text": body_text,
        "body_source": body_source,
        "body_char_count": len(body_text),
        "has_full_body": len(body_text) >= 200,
        "published_at": published_at,
        "timestamp_precision": timestamp_precision,
        "ingested_at": ingested_at,
    }
