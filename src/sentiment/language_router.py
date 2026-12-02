"""
Multilingual Language Distribution Audit & Routing (Issue #15).
Audits English vs Urdu / Roman-Urdu / non-English distribution in a corpus and
routes non-English articles to a multilingual sentiment model when enabled.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional

try:
    from langdetect import detect as _langdetect
except ImportError:
    _langdetect = None

_URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")
_ROMAN_URDU_MARKERS = re.compile(
    r"\b(?:hai|hain|mein|aur|nahi|kar|kiya|gaya|ke|ki|ka|se|ko|par|bhi|abhi|rupay|sarmaya)\b",
    re.IGNORECASE,
)


def detect_language(text: str) -> str:
    """Classifies text into 'en', 'ur', 'roman_ur', 'other', or 'unknown'."""
    t = (text or "").strip()
    if len(t) < 12:
        return "unknown"

    urdu_chars = len(_URDU_SCRIPT_RE.findall(t))
    latin_chars = len(re.findall(r"[A-Za-z]", t))
    if urdu_chars >= 6 and urdu_chars >= 0.25 * max(1, urdu_chars + latin_chars):
        return "ur"

    words = t.split()
    if len(words) >= 6:
        roman_hits = len(_ROMAN_URDU_MARKERS.findall(t))
        if roman_hits >= 3 and (roman_hits / len(words)) >= 0.18:
            return "roman_ur"

    if _langdetect is not None:
        try:
            code = _langdetect(t[:1000])
            if code in {"en", "ur"}:
                return code
            return code
        except Exception:
            pass

    return "en" if latin_chars > 0 else "unknown"


def audit_language_distribution(
    texts: Iterable[str],
    enable_threshold_pct: float = 2.0,
) -> Dict[str, Any]:
    """Audits language shares and recommends whether multilingual routing should be enabled."""
    counts: Counter[str] = Counter()
    total = 0
    for txt in texts:
        counts[detect_language(txt)] += 1
        total += 1

    if total == 0:
        return {
            "total": 0,
            "counts": {},
            "percentages": {},
            "non_english_pct": 0.0,
            "recommend_multilingual_routing": False,
        }

    pcts = {k: round(100.0 * v / total, 2) for k, v in counts.items()}
    non_en = sum(v for k, v in counts.items() if k not in {"en", "unknown"})
    non_en_pct = round(100.0 * non_en / total, 2)
    return {
        "total": total,
        "counts": dict(counts),
        "percentages": pcts,
        "non_english_pct": non_en_pct,
        "recommend_multilingual_routing": non_en_pct >= enable_threshold_pct,
    }


class MultilingualSentimentRouter:
    """
    Routes English texts to PSX FinBERT and non-English texts (Urdu/multilingual)
    to a configurable multilingual transformer when enabled (Issue #15).
    """

    def __init__(
        self,
        english_analyzer: Any,
        enable_multilingual: bool = False,
        multilingual_model_name: str = "cardiffnlp/twitter-xlm-roberta-base-sentiment",
    ) -> None:
        self.english_analyzer = english_analyzer
        self.enable_multilingual = enable_multilingual
        self.multilingual_model_name = multilingual_model_name
        self._multi_pipeline = None

    def _ensure_multilingual(self) -> None:
        if self._multi_pipeline is None and self.enable_multilingual:
            from transformers import pipeline

            self._multi_pipeline = pipeline(
                "sentiment-analysis",
                model=self.multilingual_model_name,
                truncation=True,
                max_length=512,
            )

    def analyze(self, text: str) -> Dict[str, Any]:
        lang = detect_language(text)
        if lang != "en" and self.enable_multilingual:
            try:
                self._ensure_multilingual()
                out = self._multi_pipeline(text[:1500])[0]
                lbl_raw = str(out.get("label", "neutral")).upper()
                lbl = "POSITIVE" if "POS" in lbl_raw else ("NEGATIVE" if "NEG" in lbl_raw else "NEUTRAL")
                conf = float(out.get("score", 0.5))
                score = conf if lbl == "POSITIVE" else (-conf if lbl == "NEGATIVE" else 0.0)
                return {
                    "sentiment_label": lbl,
                    "sentiment_score": round(score, 4),
                    "confidence": round(conf, 4),
                    "language": lang,
                    "routed_model": self.multilingual_model_name,
                }
            except Exception:
                pass

        res = dict(self.english_analyzer.analyze_text(text))
        res["language"] = lang
        res["routed_model"] = getattr(self.english_analyzer, "model_name", "ProsusAI/finbert")
        return res
