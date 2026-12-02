"""
Pre-Sentiment Financial Domain Relevance Filter (Issue #2).
Filters out non-financial news (sports, entertainment, crime, politics without
economic impact) BEFORE running FinBERT sentiment inference.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

_FINANCIAL_POSITIVE_PATTERNS: Tuple[Tuple[str, float], ...] = (
    (r"\b(?:psx|kse-?100|kse-?30|kmi-?30|pakistan stock exchange|bourse|equities|stock market)\b", 3.0),
    (r"\b(?:sbp|state bank of pakistan|policy rate|monetary policy|kibor|t-?bills?|pib|sukuk)\b", 2.5),
    (r"\b(?:imf|world bank|adb|eurobond|forex reserves|current account|trade deficit|remittances|cpi|inflation|gdp|fbr|fiscal deficit)\b", 2.0),
    (r"\b(?:earnings|net profit|profit after tax|eps|dividend|bonus shares|payout|quarterly results|annual results|financial results|revenue|ebitda|margin)\b", 2.5),
    (r"\b(?:board meeting|book closure|agm|egm|material information|rights issue|buyback|ipo|merger|acquisition|secp)\b", 2.5),
    (r"\b(?:rupee|pkr|usd/pkr|exchange rate|interbank|oil price|brent|crude|gas tariff|power tariff|circular debt|nepra|ogra)\b", 1.8),
    (r"\b(?:cement dispatches|urea|dap|fertilizer|auto sales|pama|textile exports|it exports|refinery|commercial banks?|deposits|advances)\b", 1.8),
    (r"\b(?:ogdc|ppl|mari|pso|mebl|hbl|ubl|mcb|luck|dgkc|engro|efert|ffc|hubc|sys|trg|kel|sngp|ssgc|indu|mtl|searl)\b", 2.5),
)

_NON_FINANCIAL_NEGATIVE_PATTERNS: Tuple[Tuple[str, float], ...] = (
    (r"\b(?:cricket|psl|pcb|babar azam|shaheen|wicket|innings|test match|odi|t20|football|fifa|olympics|tennis|hockey)\b", -3.5),
    (r"\b(?:bollywood|lollywood|film festival|cinema|box office|actress|actor|drama serial|celebrity|concert|music album)\b", -3.5),
    (r"\b(?:murder|homicide|robbery|dacoit|kidnapp(?:ed|ing)|rape|police encounter|fir registered|road accident|drowned)\b", -3.0),
    (r"\b(?:weather forecast|monsoon rain|heatwave|earthquake tremor|horoscope|recipe|fashion week)\b", -2.5),
)

_COMPILED_POS = [(re.compile(p, re.IGNORECASE), w) for p, w in _FINANCIAL_POSITIVE_PATTERNS]
_COMPILED_NEG = [(re.compile(p, re.IGNORECASE), w) for p, w in _NON_FINANCIAL_NEGATIVE_PATTERNS]

_URL_NON_FINANCIAL_SEGMENTS = ("/sport/", "/sports/", "/entertainment/", "/lifestyle/", "/images/", "/prism/", "/life-style/")
_URL_FINANCIAL_SEGMENTS = ("/business", "/markets", "/economy", "/companies", "/finance", "/psx")


def score_financial_relevance(
    headline: str,
    body_text: str = "",
    url: str = "",
    matched_tickers: Optional[List[str]] = None,
    min_score: float = 1.8,
) -> Dict[str, Any]:
    """
    Computes an interpretable financial domain relevance score.
    Returns `is_financial_relevant: bool` plus matched/excluded signals for auditing.
    """
    h = (headline or "").strip()
    b = (body_text or "").strip()[:2000]
    u = (url or "").lower()

    score = 0.0
    matched_signals: List[str] = []
    excluded_signals: List[str] = []

    if any(seg in u for seg in _URL_FINANCIAL_SEGMENTS):
        score += 1.0
        matched_signals.append("url_financial_section")
    if any(seg in u for seg in _URL_NON_FINANCIAL_SEGMENTS):
        score -= 3.0
        excluded_signals.append("url_non_financial_section")

    if matched_tickers:
        score += min(3.0, 2.0 * len(matched_tickers))
        matched_signals.append(f"tickers:{','.join(matched_tickers[:5])}")

    # Headline carries 1.5x weight compared to body mentions
    for pattern, weight in _COMPILED_POS:
        if pattern.search(h):
            score += weight * 1.5
            matched_signals.append(pattern.pattern[:32])
        elif b and pattern.search(b):
            score += weight
            matched_signals.append(pattern.pattern[:32])

    for pattern, weight in _COMPILED_NEG:
        if pattern.search(h):
            score += weight * 1.5
            excluded_signals.append(pattern.pattern[:32])
        elif b and pattern.search(b):
            score += weight * 0.7
            excluded_signals.append(pattern.pattern[:32])

    return {
        "is_financial_relevant": score >= min_score,
        "relevance_score": round(score, 3),
        "matched_signals": matched_signals[:8],
        "excluded_signals": excluded_signals[:5],
    }
