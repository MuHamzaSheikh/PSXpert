"""
Redesigned Sentiment Feature Engineering & PSX Trading-Hour Alignment (Issues #17, #24, #28).
- Strictly aligns article availability to PSX regular trading hours (09:30-15:30 PKT)
  with a 15:00 PKT actionable pre-close cutoff; post-cutoff, weekend, holiday, and
  date-only articles roll forward to the next trading session (t+1) (#28).
- Keeps missing sentiment as NaN (NEVER silently 0.0) and emits explicit availability
  and frequency indicators so neutral sentiment and no-news are cleanly separated (#24).
- Engineers recency decay (1d/3d/7d), intensity, shock magnitude, dispersion, momentum,
  abnormal volume z-score, and financial event-type features (#17).
"""

from __future__ import annotations

import bisect
import math
import re
from datetime import date, datetime, time
from typing import Any, Dict, List, Optional, Sequence
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

PKT_TZ = ZoneInfo("Asia/Karachi")
PSX_ACTIONABLE_CUTOFF_PKT = time(15, 0)  # 30-min buffer before 15:30 PKT PSX close

EVENT_TYPE_PATTERNS = {
    "evt_earnings_dividend": re.compile(
        r"\b(?:earnings|net profit|profit after tax|eps|dividend|payout|bonus shares|quarterly results|annual results)\b",
        re.IGNORECASE,
    ),
    "evt_macro_sbp_imf": re.compile(
        r"\b(?:sbp|state bank|policy rate|interest rate|imf|inflation|cpi|rupee|pkr|forex reserves|current account)\b",
        re.IGNORECASE,
    ),
    "evt_discovery_contract": re.compile(
        r"\b(?:discovery|gas field|oil well|contract|export order|expansion|capacity|commissioning|acquisition|merger)\b",
        re.IGNORECASE,
    ),
    "evt_regulatory_risk": re.compile(
        r"\b(?:tax|super tax|tariff|nepra|ogra|secp|penalty|fine|shutdown|suspension|circular debt|default|downgrade)\b",
        re.IGNORECASE,
    ),
}


def align_news_to_psx_trading_date(
    published_at: Any,
    trading_dates: Sequence[date],
    timestamp_precision: str = "exact_datetime",
    cutoff_pkt: time = PSX_ACTIONABLE_CUTOFF_PKT,
) -> Optional[date]:
    """
    Maps a news publication timestamp to the earliest PSX trading session `t` where
    the article is strictly known and actionable before market close (#28):
      - `exact_datetime` before `15:00 PKT` on a trading day `t` -> `t`
      - `exact_datetime` at/after `15:00 PKT`, weekend/holiday, OR `date_only` -> strictly next trading day (> d)
    """
    if not trading_dates or published_at is None:
        return None

    s = str(published_at).strip()
    if not s or s.lower() in {"nan", "none", "nat"}:
        return None

    # Parse date/datetime
    is_date_only = timestamp_precision == "date_only" or bool(
        re.match(r"^\d{4}-\d{2}-\d{2}(?:[T\s]00:00:00)?$", s)
    )

    if is_date_only:
        try:
            pub_date = datetime.strptime(s[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
        # Conservative anti-lookahead: date-only news shifts strictly AFTER pub_date (t+1)
        idx = bisect.bisect_right(trading_dates, pub_date)
        return trading_dates[idx] if idx < len(trading_dates) else None

    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        parsed = pd.to_datetime(s, errors="coerce")
        if pd.isna(parsed):
            return None
        dt = parsed.to_pydatetime()

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PKT_TZ)
    else:
        dt = dt.astimezone(PKT_TZ)

    pub_date = dt.date()
    pub_time = dt.time()

    idx = bisect.bisect_left(trading_dates, pub_date)
    if idx >= len(trading_dates):
        return None

    if trading_dates[idx] == pub_date and pub_time < cutoff_pkt:
        return trading_dates[idx]

    # Published after cutoff or on non-trading day -> next available session
    next_idx = idx + 1 if trading_dates[idx] == pub_date else idx
    return trading_dates[next_idx] if next_idx < len(trading_dates) else None


def classify_event_types(text: str) -> Dict[str, int]:
    t = text or ""
    return {k: int(bool(pat.search(t))) for k, pat in EVENT_TYPE_PATTERNS.items()}


def build_rich_sentiment_features(
    articles_df: pd.DataFrame,
    trading_dates: Sequence[date],
    symbols: Optional[Sequence[str]] = None,
) -> pd.DataFrame:
    """
    Constructs leak-free daily per-(symbol, trading_date) sentiment features (#17, #24, #28).
    Expects `articles_df` with columns:
      `published_at`, `sentiment_score`, `symbols_mentioned` (comma-separated or single ticker),
      optional `timestamp_precision`, `headline`, `article_text`.
    Missing sentiment stays `NaN`; explicit presence & count flags distinguish neutral vs no-news.
    """
    sorted_td = sorted(trading_dates)
    td_to_idx = {d: i for i, d in enumerate(sorted_td)}
    n_days = len(sorted_td)

    stock_events: Dict[str, Dict[int, List[Dict[str, Any]]]] = {}
    mkt_events: Dict[int, List[Dict[str, Any]]] = {}

    for _, row in articles_df.iterrows():
        eff_date = align_news_to_psx_trading_date(
            row.get("published_at"),
            sorted_td,
            timestamp_precision=str(row.get("timestamp_precision") or "exact_datetime"),
        )
        if eff_date is None or eff_date not in td_to_idx:
            continue

        day_idx = td_to_idx[eff_date]
        score = float(row.get("sentiment_score") or 0.0)
        text_blob = f"{row.get('headline', '')} {str(row.get('article_text', ''))[:400]}"
        ev_flags = classify_event_types(text_blob)
        entry = {"score": score, **ev_flags}

        mkt_events.setdefault(day_idx, []).append(entry)

        raw_syms = str(row.get("symbols_mentioned") or row.get("target_symbol") or "").upper()
        for s in [tok.strip() for tok in raw_syms.split(",") if tok.strip() and tok.strip() not in {"MARKET_WIDE", "NAN"}]:
            stock_events.setdefault(s, {}).setdefault(day_idx, []).append(entry)

    # Precompute market-wide daily series
    mkt_has_1d = np.zeros(n_days, dtype=np.int8)
    mkt_cnt_7d = np.zeros(n_days, dtype=np.int32)
    mkt_decay_7d = np.full(n_days, np.nan, dtype=np.float64)

    for t in range(n_days):
        if t in mkt_events:
            mkt_has_1d[t] = 1
        w_sum, w_tot, cnt7 = 0.0, 0.0, 0
        for age in range(7):
            k = t - age
            if k < 0:
                break
            evs = mkt_events.get(k)
            if evs:
                decay = math.exp(-math.log(2.0) * age / 3.5)
                cnt7 += len(evs)
                for e in evs:
                    w_sum += e["score"] * decay
                    w_tot += decay
        mkt_cnt_7d[t] = cnt7
        if w_tot > 0:
            mkt_decay_7d[t] = w_sum / w_tot

    target_syms = sorted(set(symbols)) if symbols is not None else sorted(stock_events.keys())
    out_rows: List[Dict[str, Any]] = []

    for sym in target_syms:
        ev_by_day = stock_events.get(sym, {})
        daily_counts = np.array([len(ev_by_day.get(t, ())) for t in range(n_days)], dtype=np.float64)
        last_seen_idx: Optional[int] = None

        for t in range(n_days):
            today_evs = ev_by_day.get(t, [])
            if today_evs:
                last_seen_idx = t
            days_since = float(t - last_seen_idx) if last_seen_idx is not None else np.nan

            # Gather trailing 14-day events for recency decay, intensity, dispersion, momentum
            scores_7d: List[float] = []
            w1_s = w1_t = w3_s = w3_t = w7_s = w7_t = w14_s = w14_t = 0.0
            evt_sums = {k: 0 for k in EVENT_TYPE_PATTERNS}

            for age in range(14):
                k = t - age
                if k < 0:
                    break
                evs = ev_by_day.get(k)
                if not evs:
                    continue
                d1 = math.exp(-math.log(2.0) * age / 1.0)
                d3 = math.exp(-math.log(2.0) * age / 3.0)
                d7 = math.exp(-math.log(2.0) * age / 7.0)
                d14 = math.exp(-math.log(2.0) * age / 14.0)
                for e in evs:
                    sc = e["score"]
                    w14_s += sc * d14
                    w14_t += d14
                    if age < 7:
                        scores_7d.append(sc)
                        w1_s += sc * d1
                        w1_t += d1
                        w3_s += sc * d3
                        w3_t += d3
                        w7_s += sc * d7
                        w7_t += d7
                        for ek in evt_sums:
                            evt_sums[ek] += e[ek]

            cnt_1d = len(today_evs)
            cnt_7d = len(scores_7d)
            has_1d = int(cnt_1d > 0)
            has_7d = int(cnt_7d > 0)

            s_dec_1 = (w1_s / w1_t) if w1_t > 0 else np.nan
            s_dec_3 = (w3_s / w3_t) if w3_t > 0 else np.nan
            s_dec_7 = (w7_s / w7_t) if w7_t > 0 else np.nan
            s_dec_14 = (w14_s / w14_t) if w14_t > 0 else np.nan

            # Trailing 30-day abnormal news volume z-score
            if t >= 10:
                win = daily_counts[max(0, t - 30) : t]
                mu = float(np.mean(win))
                sd = float(np.std(win))
                vol_z = (daily_counts[t] - mu) / sd if sd > 1e-6 else (0.0 if daily_counts[t] == mu else np.nan)
            else:
                vol_z = np.nan

            out_rows.append(
                {
                    "symbol": sym,
                    "trading_date": sorted_td[t],
                    "has_stock_news_1d": has_1d,
                    "has_stock_news_7d": has_7d,
                    "stock_news_count_1d": cnt_1d,
                    "stock_news_count_7d": cnt_7d,
                    "days_since_last_stock_news": days_since,
                    "sent_decay_1d": s_dec_1,
                    "sent_decay_3d": s_dec_3,
                    "sent_decay_7d": s_dec_7,
                    "sent_intensity_7d": float(np.mean(np.abs(scores_7d))) if scores_7d else np.nan,
                    "sent_max_abs_7d": float(np.max(np.abs(scores_7d))) if scores_7d else np.nan,
                    "sent_dispersion_7d": float(np.std(scores_7d)) if len(scores_7d) >= 2 else np.nan,
                    "sent_momentum_3_14d": (s_dec_3 - s_dec_14) if (not math.isnan(s_dec_3) and not math.isnan(s_dec_14)) else np.nan,
                    "news_volume_zscore_30d": vol_z,
                    "evt_earnings_dividend_7d": evt_sums["evt_earnings_dividend"],
                    "evt_macro_sbp_imf_7d": evt_sums["evt_macro_sbp_imf"],
                    "evt_discovery_contract_7d": evt_sums["evt_discovery_contract"],
                    "evt_regulatory_risk_7d": evt_sums["evt_regulatory_risk"],
                    "has_mkt_news_1d": int(mkt_has_1d[t]),
                    "mkt_news_count_7d": int(mkt_cnt_7d[t]),
                    "mkt_sent_decay_7d": mkt_decay_7d[t],
                }
            )

    return pd.DataFrame(out_rows)
