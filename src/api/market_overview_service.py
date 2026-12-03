"""
Centralized Market Overview & Daily Briefing Service for PSXpert.
Computes verified index analytics, breadth, sector performance, rankings,
historical risk metrics, sentiment decomposition, and grounded AI commentary
from `market_indices`, `stock_prices`, `companies`, and `news_sentiment`.
"""

import math
import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

_CACHE_TTL_SECONDS = 60.0
_overview_cache: Dict[str, Any] = {"ts": 0.0, "payload": None}


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


def _classify_sentiment(score: float) -> str:
    if score < 25:
        return "EXTREME FEAR"
    if score < 45:
        return "FEAR"
    if score <= 55:
        return "NEUTRAL"
    if score <= 75:
        return "GREED"
    return "EXTREME GREED"


def _compute_return(closes: np.ndarray, lookback_bars: int) -> Optional[float]:
    if len(closes) <= lookback_bars or closes[-1 - lookback_bars] <= 0:
        return None
    return round(float(((closes[-1] / closes[-1 - lookback_bars]) - 1.0) * 100.0), 2)


def _compute_max_drawdown(closes: np.ndarray) -> Optional[float]:
    if len(closes) < 2:
        return None
    running_max = np.maximum.accumulate(closes)
    valid = running_max > 0
    if not np.any(valid):
        return None
    drawdowns = ((closes[valid] - running_max[valid]) / running_max[valid]) * 100.0
    return round(float(np.min(drawdowns)), 2)


def _compute_annualized_vol(closes: np.ndarray, window: int) -> Optional[float]:
    if len(closes) < window + 1:
        return None
    tail = closes[-(window + 1) :]
    prev = tail[:-1]
    curr = tail[1:]
    valid = prev > 0
    if np.sum(valid) < 2:
        return None
    rets = (curr[valid] - prev[valid]) / prev[valid]
    return round(float(np.std(rets, ddof=1) * math.sqrt(252.0) * 100.0), 2)


def _fetch_index_snapshot(
    session: Session, symbol: str, display_name: str
) -> Dict[str, Any]:
    rows = session.execute(
        text(
            """
            SELECT trading_date, open, high, low, close, volume, point_change, pct_change
            FROM market_indices
            WHERE index_symbol = :sym
            ORDER BY trading_date DESC
            LIMIT 25;
            """
        ),
        {"sym": symbol},
    ).fetchall()

    if not rows:
        return {
            "index_symbol": symbol,
            "name": display_name,
            "available": False,
            "unavailable_reason": f"Index feed for {symbol} is not ingested in psxpert.db.",
        }

    latest = rows[0]
    close_val = _safe_float(latest[4])
    prev_close = _safe_float(rows[1][4], close_val) if len(rows) > 1 else close_val
    raw_pt = _safe_float(latest[6])
    raw_pct = _safe_float(latest[7])
    if raw_pt != 0.0:
        pt_chg = round(raw_pt, 2)
        pct_chg = round(raw_pct, 2) if raw_pct != 0.0 else (round((pt_chg / prev_close) * 100.0, 2) if prev_close > 0 else 0.0)
        prev_close = round(close_val - pt_chg, 2)
    else:
        pt_chg = round(close_val - prev_close, 2)
        pct_chg = round((pt_chg / prev_close) * 100.0, 2) if prev_close > 0 else 0.0
    sparkline = [round(_safe_float(r[4]), 2) for r in reversed(rows[:20])]

    return {
        "index_symbol": symbol,
        "name": display_name,
        "available": True,
        "trading_date": str(latest[0]),
        "open": round(_safe_float(latest[1]), 2),
        "high": round(_safe_float(latest[2]), 2),
        "low": round(_safe_float(latest[3]), 2),
        "close": round(close_val, 2),
        "previous_close": round(prev_close, 2),
        "point_change": round(pt_chg, 2),
        "pct_change": round(pct_chg, 2),
        "volume": int(_safe_float(latest[5])),
        "sparkline": sparkline,
    }


def _fetch_kse_historical_analytics(session: Session) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    rows = session.execute(
        text(
            """
            SELECT trading_date, high, low, close, volume
            FROM market_indices
            WHERE index_symbol = 'KSE100'
            ORDER BY trading_date ASC;
            """
        )
    ).fetchall()

    if not rows:
        return {
            "available": False,
            "total_sessions": 0,
            "returns": {},
        }, []

    dates = [str(r[0]) for r in rows]
    closes = np.array([_safe_float(r[3]) for r in rows], dtype=float)
    raw_highs = np.array([_safe_float(r[1]) for r in rows], dtype=float)
    raw_lows = np.array([_safe_float(r[2]) for r in rows], dtype=float)
    highs = np.where(raw_highs > 0, raw_highs, closes)
    lows = np.where(raw_lows > 0, raw_lows, closes)
    volumes = [_safe_float(r[4]) for r in rows]

    # 52W window (~252 trading sessions)
    tail_252_h = highs[-252:] if len(highs) >= 252 else highs
    tail_252_l = lows[-252:] if len(lows) >= 252 else lows
    tail_252_c = closes[-252:] if len(closes) >= 252 else closes

    ath_idx = int(np.argmax(highs))
    atl_idx = int(np.argmin(lows))

    analytics = {
        "available": True,
        "total_sessions": len(rows),
        "start_date": dates[0],
        "end_date": dates[-1],
        "high_52w": round(float(np.max(tail_252_h)), 2),
        "low_52w": round(float(np.min(tail_252_l)), 2),
        "all_time_high": round(float(highs[ath_idx]), 2),
        "all_time_high_date": dates[ath_idx],
        "all_time_low": round(float(lows[atl_idx]), 2),
        "all_time_low_date": dates[atl_idx],
        "max_drawdown_1y_pct": _compute_max_drawdown(tail_252_c),
        "max_drawdown_all_pct": _compute_max_drawdown(closes),
        "volatility_20d_pct": _compute_annualized_vol(closes, 20),
        "volatility_60d_pct": _compute_annualized_vol(closes, 60),
        "volatility_252d_pct": _compute_annualized_vol(closes, 252),
        "returns": {
            "1W": _compute_return(closes, 5),
            "1M": _compute_return(closes, 21),
            "3M": _compute_return(closes, 63),
            "6M": _compute_return(closes, 126),
            "1Y": _compute_return(closes, 252),
            "5Y": _compute_return(closes, 1260),
            "ALL": round(float(((closes[-1] / closes[0]) - 1.0) * 100.0), 2) if closes[0] > 0 else None,
        },
    }

    vol_history: List[Dict[str, Any]] = []
    for d, v, c in zip(dates[-60:], volumes[-60:], closes[-60:]):
        if v > 0:
            vol_history.append({"date": d, "volume": int(v), "close": round(float(c), 2)})

    return analytics, vol_history


def _build_stock_and_sector_metrics(session: Session) -> Dict[str, Any]:
    latest_date_row = session.execute(
        text("SELECT MAX(trading_date) FROM stock_prices;")
    ).fetchone()
    latest_date = str(latest_date_row[0]) if latest_date_row and latest_date_row[0] else None
    if not latest_date:
        return {
            "latest_date": None,
            "breadth": {"advances": 0, "declines": 0, "unchanged": 0, "total": 0, "advance_decline_ratio": None, "advances_pct": 0.0, "declines_pct": 0.0, "unchanged_pct": 0.0},
            "trading_activity": {"total_volume": 0, "total_turnover_pkr": 0.0, "active_stocks": 0},
            "sectors": [],
            "top_gainers": [],
            "top_losers": [],
            "most_active_volume": [],
            "most_active_turnover": [],
            "market_avg_pct": 0.0,
        }

    rows = session.execute(
        text(
            """
            SELECT s.symbol, c.company_name, c.sector, s.open, s.high, s.low, s.close, s.volume,
                   c.is_kse100, c.is_shariah
            FROM stock_prices s
            JOIN companies c ON s.symbol = c.symbol
            WHERE s.trading_date = :dt;
            """
        ),
        {"dt": latest_date},
    ).fetchall()

    advances = 0
    declines = 0
    unchanged = 0
    total_volume = 0
    total_turnover = 0.0

    stocks: List[Dict[str, Any]] = []
    sector_map: Dict[str, List[Dict[str, Any]]] = {}

    for r in rows:
        sym, name, sector, op, hi, lo, cl, vol, is_k100, is_shar = r
        open_p = _safe_float(op)
        close_p = _safe_float(cl)
        volume = int(_safe_float(vol))
        pt_chg = round(close_p - open_p, 2) if open_p > 0 else 0.0
        pct_chg = round(((close_p - open_p) / open_p) * 100.0, 2) if open_p > 0 else 0.0
        turnover = round(close_p * volume, 2)

        if open_p > 0:
            if close_p > open_p:
                advances += 1
            elif close_p < open_p:
                declines += 1
            else:
                unchanged += 1
        else:
            unchanged += 1

        total_volume += volume
        total_turnover += turnover

        item = {
            "symbol": sym,
            "company_name": name,
            "sector": sector or "MISCELLANEOUS",
            "open": round(open_p, 2),
            "high": round(_safe_float(hi), 2),
            "low": round(_safe_float(lo), 2),
            "close": round(close_p, 2),
            "point_change": pt_chg,
            "pct_change": pct_chg,
            "volume": volume,
            "turnover": turnover,
            "is_kse100": bool(is_k100),
            "is_shariah": bool(is_shar),
        }
        stocks.append(item)
        sector_map.setdefault(item["sector"], []).append(item)

    total = len(stocks)
    ad_ratio = round(advances / declines, 2) if declines > 0 else (float(advances) if advances > 0 else None)
    market_avg_pct = round(sum(s["pct_change"] for s in stocks) / total, 2) if total > 0 else 0.0

    sectors: List[Dict[str, Any]] = []
    for sec_name, members in sector_map.items():
        cnt = len(members)
        sec_adv = sum(1 for m in members if m["close"] > m["open"] and m["open"] > 0)
        sec_dec = sum(1 for m in members if m["close"] < m["open"] and m["open"] > 0)
        sec_unc = cnt - sec_adv - sec_dec
        sec_vol = sum(m["volume"] for m in members)
        sec_turn = round(sum(m["turnover"] for m in members), 2)
        avg_pct = round(sum(m["pct_change"] for m in members) / cnt, 2) if cnt > 0 else 0.0
        weighted_pct = (
            round(sum(m["pct_change"] * m["turnover"] for m in members) / sec_turn, 2)
            if sec_turn > 0
            else avg_pct
        )
        rel_strength = round(avg_pct - market_avg_pct, 2)

        if avg_pct >= 0 and rel_strength >= 0:
            quadrant = "Leading"
        elif avg_pct < 0 and rel_strength >= 0:
            quadrant = "Improving"
        elif avg_pct >= 0 and rel_strength < 0:
            quadrant = "Weakening"
        else:
            quadrant = "Lagging"

        sorted_members = sorted(members, key=lambda x: x["pct_change"], reverse=True)
        sectors.append(
            {
                "sector": sec_name,
                "stock_count": cnt,
                "advances": sec_adv,
                "declines": sec_dec,
                "unchanged": sec_unc,
                "avg_pct_change": avg_pct,
                "weighted_pct_change": weighted_pct,
                "relative_strength": rel_strength,
                "rotation_quadrant": quadrant,
                "total_volume": sec_vol,
                "total_turnover": sec_turn,
                "constituents": sorted_members,
            }
        )

    sectors.sort(key=lambda x: x["avg_pct_change"], reverse=True)

    gainers = sorted([s for s in stocks if s["pct_change"] > 0], key=lambda x: x["pct_change"], reverse=True)[:15]
    losers = sorted([s for s in stocks if s["pct_change"] < 0], key=lambda x: x["pct_change"])[:15]
    most_vol = sorted(stocks, key=lambda x: x["volume"], reverse=True)[:15]
    most_turn = sorted(stocks, key=lambda x: x["turnover"], reverse=True)[:15]

    return {
        "latest_date": latest_date,
        "market_avg_pct": market_avg_pct,
        "breadth": {
            "advances": advances,
            "declines": declines,
            "unchanged": unchanged,
            "total": total,
            "advance_decline_ratio": ad_ratio,
            "advances_pct": round((advances / total) * 100.0, 1) if total > 0 else 0.0,
            "declines_pct": round((declines / total) * 100.0, 1) if total > 0 else 0.0,
            "unchanged_pct": round((unchanged / total) * 100.0, 1) if total > 0 else 0.0,
        },
        "trading_activity": {
            "total_volume": total_volume,
            "total_turnover_pkr": round(total_turnover, 2),
            "active_stocks": total,
        },
        "sectors": sectors,
        "top_gainers": gainers,
        "top_losers": losers,
        "most_active_volume": most_vol,
        "most_active_turnover": most_turn,
    }


def _compute_sentiment_breakdown(
    session: Session,
    breadth: Dict[str, Any],
    sectors: List[Dict[str, Any]],
    hist: Dict[str, Any],
) -> Dict[str, Any]:
    adv = breadth.get("advances", 0)
    dec = breadth.get("declines", 0)
    breadth_score = round(_clamp((adv / max(1, adv + dec)) * 100.0), 1)

    ret_1m = hist.get("returns", {}).get("1M")
    momentum_score = round(_clamp(50.0 + ((ret_1m if ret_1m is not None else 0.0) * 3.0)), 1)

    vol_20d = hist.get("volatility_20d_pct")
    volatility_score = round(_clamp(100.0 - ((vol_20d if vol_20d is not None else 18.0) * 2.2)), 1)

    pos_sectors = sum(1 for s in sectors if s["avg_pct_change"] > 0)
    sector_score = round(_clamp((pos_sectors / max(1, len(sectors))) * 100.0), 1)

    # Check FinBERT news sentiment in DB (do not fabricate if 0 rows)
    sent_rows = session.execute(
        text(
            """
            SELECT sentiment_label, COUNT(*)
            FROM news_sentiment
            WHERE model_name = 'finbert'
            GROUP BY sentiment_label;
            """
        )
    ).fetchall()
    sent_map = {str(r[0]).upper(): int(r[1]) for r in sent_rows}
    news_total = sum(sent_map.values())

    components: List[Dict[str, Any]] = [
        {
            "key": "breadth",
            "label": "Market Breadth",
            "score": breadth_score,
            "weight": 0.35,
            "available": True,
            "detail": f"{adv} advancing vs {dec} declining equities",
        },
        {
            "key": "momentum",
            "label": "KSE-100 1M Momentum",
            "score": momentum_score,
            "weight": 0.30,
            "available": ret_1m is not None,
            "detail": f"1M KSE-100 return: {ret_1m:+.2f}%" if ret_1m is not None else "Insufficient return window",
        },
        {
            "key": "volatility",
            "label": "Volatility Calmness (20D)",
            "score": volatility_score,
            "weight": 0.20,
            "available": vol_20d is not None,
            "detail": f"20D annualized volatility: {vol_20d:.2f}%" if vol_20d is not None else "Volatility window unavailable",
        },
        {
            "key": "sector_participation",
            "label": "Sector Participation",
            "score": sector_score,
            "weight": 0.15,
            "available": len(sectors) > 0,
            "detail": f"{pos_sectors} of {len(sectors)} sectors positive",
        },
    ]

    if news_total > 0:
        pos_n = sent_map.get("POSITIVE", 0)
        neg_n = sent_map.get("NEGATIVE", 0)
        news_score = round(_clamp(50.0 + ((pos_n - neg_n) / news_total) * 50.0), 1)
        # Re-normalize weights slightly to incorporate news
        for c in components:
            c["weight"] = round(c["weight"] * 0.85, 3)
        components.append(
            {
                "key": "news_sentiment",
                "label": "FinBERT News Sentiment",
                "score": news_score,
                "weight": 0.15,
                "available": True,
                "detail": f"{pos_n} positive, {neg_n} negative across {news_total} articles",
            }
        )
    else:
        components.append(
            {
                "key": "news_sentiment",
                "label": "FinBERT News Sentiment",
                "score": None,
                "weight": 0.0,
                "available": False,
                "detail": "0 scored news articles in local DB; excluded from composite weight.",
            }
        )

    total_w = sum(c["weight"] for c in components if c["available"] and c["score"] is not None)
    overall = (
        round(
            sum(c["score"] * c["weight"] for c in components if c["available"] and c["score"] is not None)
            / total_w,
            1,
        )
        if total_w > 0
        else 50.0
    )

    return {
        "score": overall,
        "classification": _classify_sentiment(overall),
        "methodology": "Weighted composite of observed equity breadth, KSE-100 20D momentum, 20D realized volatility calmness, and sector participation (plus FinBERT news when ingested).",
        "components": components,
    }


def _fetch_corporate_events_and_announcements(session: Session) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    ann_rows = session.execute(
        text(
            """
            SELECT id, symbol, title, posting_date, category, document_url
            FROM corporate_announcements
            ORDER BY posting_date DESC
            LIMIT 10;
            """
        )
    ).fetchall()

    payout_rows = session.execute(
        text(
            """
            SELECT id, symbol, announcement_date, payout_type, dividend_per_share, payout_percentage, fiscal_year
            FROM corporate_payouts
            ORDER BY announcement_date DESC
            LIMIT 10;
            """
        )
    ).fetchall()

    announcements = {
        "available": len(ann_rows) > 0,
        "count": len(ann_rows),
        "items": [
            {
                "id": r[0],
                "symbol": r[1],
                "title": r[2],
                "date": str(r[3]),
                "category": r[4],
                "document_url": r[5],
            }
            for r in ann_rows
        ],
    }

    events_items = []
    for r in payout_rows:
        parts = []
        if r[3]:
            parts.append(str(r[3]))
        if r[4]:
            parts.append(f"PKR {r[4]}/sh")
        if r[5]:
            parts.append(f"({r[5]}%)")
        events_items.append(
            {
                "id": f"payout-{r[0]}",
                "symbol": r[1],
                "title": " ".join(parts) or "Corporate Payout",
                "date": str(r[2]),
                "fiscal_period": r[6] or "",
                "type": r[3] or "Dividend / Payout",
            }
        )

    corporate_events = {
        "available": len(events_items) > 0,
        "count": len(events_items),
        "items": events_items,
        "unavailable_reason": None
        if events_items
        else "No verified upcoming board meetings or corporate payout records are currently populated in corporate_payouts / corporate_announcements.",
    }
    return announcements, corporate_events


def _build_grounded_narratives(
    kse: Dict[str, Any],
    breadth: Dict[str, Any],
    trading: Dict[str, Any],
    sectors: List[Dict[str, Any]],
    gainers: List[Dict[str, Any]],
    losers: List[Dict[str, Any]],
    most_vol: List[Dict[str, Any]],
    hist: Dict[str, Any],
    sentiment: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    dt = kse.get("trading_date") or "Latest Session"
    close_v = kse.get("close", 0.0)
    pt_c = kse.get("point_change", 0.0)
    pct_c = kse.get("pct_change", 0.0)
    direction_word = "advanced" if pt_c >= 0 else "declined"

    top_sec = sectors[:3]
    bot_sec = sorted(sectors, key=lambda x: x["avg_pct_change"])[:3]
    top_sec_str = ", ".join(f"{s['sector']} ({s['avg_pct_change']:+.2f}%)" for s in top_sec) or "N/A"
    bot_sec_str = ", ".join(f"{s['sector']} ({s['avg_pct_change']:+.2f}%)" for s in bot_sec) or "N/A"

    lead_gainer = gainers[0] if gainers else None
    lead_loser = losers[0] if losers else None
    lead_vol = most_vol[0] if most_vol else None

    adv = breadth.get("advances", 0)
    dec = breadth.get("declines", 0)
    tot = breadth.get("total", 0)
    ad_ratio = breadth.get("advance_decline_ratio")

    vol_m = round(trading.get("total_volume", 0) / 1e6, 2)
    turn_b = round(trading.get("total_turnover_pkr", 0.0) / 1e9, 2)
    vol_20d = hist.get("volatility_20d_pct")
    dd_1y = hist.get("max_drawdown_1y_pct")
    ret_1y = hist.get("returns", {}).get("1Y")

    # Dashboard: AI Daily Market Briefing (5 structured points)
    briefing = {
        "as_of_date": dt,
        "data_source": "PSXpert SQLite Market Store (KSE100 & 506 Equities)",
        "sections": [
            {
                "id": "market_summary",
                "title": "1. What Happened in the Market",
                "summary": (
                    f"KSE-100 {direction_word} {abs(pt_c):,.2f} pts ({pct_c:+.2f}%) to close at {close_v:,.2f} on {dt}. "
                    f"Across {tot} active equities, {adv} advanced and {dec} declined (A/D ratio: {ad_ratio if ad_ratio is not None else 'N/A'})."
                ),
            },
            {
                "id": "sector_performance",
                "title": "2. Sector Winners & Laggards",
                "summary": f"Leading sectors: {top_sec_str}. Underperforming sectors: {bot_sec_str}.",
            },
            {
                "id": "company_announcements",
                "title": "3. Notable Stock Movers & Filings",
                "summary": (
                    (f"Top gainer: {lead_gainer['symbol']} ({lead_gainer['pct_change']:+.2f}%). " if lead_gainer else "")
                    + (f"Top decliner: {lead_loser['symbol']} ({lead_loser['pct_change']:+.2f}%). " if lead_loser else "")
                    + (f"Highest volume: {lead_vol['symbol']} ({lead_vol['volume']:,} shares)." if lead_vol else "")
                ).strip() or "No significant equity price movers recorded.",
            },
            {
                "id": "economic_developments",
                "title": "4. Liquidity & Macro Backdrop",
                "summary": (
                    f"Aggregate session volume reached {vol_m:,.2f}M shares with PKR {turn_b:,.2f}B turnover. "
                    + (f"20-day annualized KSE-100 volatility stands at {vol_20d:.2f}%." if vol_20d is not None else "")
                ).strip(),
            },
            {
                "id": "what_to_monitor",
                "title": "5. What Investors Should Monitor Next",
                "summary": (
                    f"Composite market sentiment reads {sentiment['score']} ({sentiment['classification']}). "
                    f"Watch whether breadth ({breadth.get('advances_pct', 0)}% advancing) confirms index direction near the 52-week high ({hist.get('high_52w', 0):,.2f})."
                ),
            },
        ],
    }

    # Market Overview: AI Market Intelligence
    intelligence = {
        "as_of_date": dt,
        "headline": f"KSE-100 {direction_word} ({pct_c:+.2f}%) with {sentiment['classification'].title()} regime ({sentiment['score']}/100)",
        "observations": [
            {
                "topic": "Overall Market Direction",
                "detail": f"KSE-100 closed at {close_v:,.2f} ({pt_c:+,.2f} pts / {pct_c:+.2f}%) on {dt}, sitting against a 52-week range of {hist.get('low_52w', 0):,.2f} – {hist.get('high_52w', 0):,.2f}.",
            },
            {
                "topic": "Leading vs Lagging Sectors",
                "detail": f"Outperformers: {top_sec_str}. Laggards: {bot_sec_str}.",
            },
            {
                "topic": "Market Breadth & Participation",
                "detail": f"{adv} advancing ({breadth.get('advances_pct', 0)}%) vs {dec} declining ({breadth.get('declines_pct', 0)}%) across {tot} stocks (A/D ratio {ad_ratio if ad_ratio is not None else 'N/A'}).",
            },
            {
                "topic": "Liquidity & Trading Activity",
                "detail": f"Total market volume: {vol_m:,.2f}M shares; total turnover: PKR {turn_b:,.2f}B. Most active by volume: {lead_vol['symbol'] if lead_vol else 'N/A'}.",
            },
            {
                "topic": "Risk, Drawdown & Historical Context",
                "detail": (
                    (f"1-year KSE-100 return: {ret_1y:+.2f}%; " if ret_1y is not None else "")
                    + (f"1-year max drawdown: {dd_1y:.2f}%; " if dd_1y is not None else "")
                    + (f"20D volatility: {vol_20d:.2f}%." if vol_20d is not None else "")
                ).strip(),
            },
        ],
    }

    return briefing, intelligence


def get_market_overview_payload(session: Session, force_refresh: bool = False) -> Dict[str, Any]:
    now = time.time()
    if (
        not force_refresh
        and _overview_cache["payload"] is not None
        and (now - _overview_cache["ts"]) < _CACHE_TTL_SECONDS
    ):
        return _overview_cache["payload"]

    kse100 = _fetch_index_snapshot(session, "KSE100", "KSE-100 Index")
    kse30 = _fetch_index_snapshot(session, "KSE30", "KSE-30 Index")
    kseall = _fetch_index_snapshot(session, "KSEALL", "All Share Index")

    hist, vol_history = _fetch_kse_historical_analytics(session)
    stock_sec = _build_stock_and_sector_metrics(session)
    sentiment = _compute_sentiment_breakdown(
        session, stock_sec["breadth"], stock_sec["sectors"], hist
    )
    announcements, corporate_events = _fetch_corporate_events_and_announcements(session)

    briefing, intelligence = _build_grounded_narratives(
        kse100,
        stock_sec["breadth"],
        stock_sec["trading_activity"],
        stock_sec["sectors"],
        stock_sec["top_gainers"],
        stock_sec["top_losers"],
        stock_sec["most_active_volume"],
        hist,
        sentiment,
    )

    payload = {
        "data_timestamp": kse100.get("trading_date") or stock_sec.get("latest_date"),
        "data_status": "EOD Historical / Delayed Dataset",
        "indices": [kse100, kse30, kseall],
        "breadth": stock_sec["breadth"],
        "trading_activity": {
            **stock_sec["trading_activity"],
            "index_volume_history": vol_history,
        },
        "sectors": stock_sec["sectors"],
        "top_gainers": stock_sec["top_gainers"],
        "top_losers": stock_sec["top_losers"],
        "most_active_volume": stock_sec["most_active_volume"],
        "most_active_turnover": stock_sec["most_active_turnover"],
        "historical_analytics": hist,
        "sentiment": sentiment,
        "ai_daily_briefing": briefing,
        "ai_market_intelligence": intelligence,
        "announcements": announcements,
        "corporate_events": corporate_events,
    }

    _overview_cache["ts"] = now
    _overview_cache["payload"] = payload
    return payload
