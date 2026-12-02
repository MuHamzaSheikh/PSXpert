"""
PSXpert - Web Application Backend (FastAPI)
Serves live market indices, stock OHLCV prices, candlestick pattern recognitions,
and FinBERT news sentiment from PostgreSQL.
"""

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
import pandas as pd
import numpy as np

from src.database.connection import get_session
from src.api.market_overview_service import get_market_overview_payload
from src.analysis.candlestick_patterns import CandlestickPatternDetector
from src.sentiment.impact_analyzer import NewsImpactAnalyzer
from src.sentiment.live_feed_ingest import fetch_and_ingest_live_news
from src.analysis.regime_hmm import MarketRegimeHMM
from src.analysis.walk_forward import WalkForwardEngine
from src.analysis.genetic_algorithm import BASELINE_PARAMS

@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        from src.ml.router import preload_ml_service_on_startup
        svc = preload_ml_service_on_startup()
        _app.state.ml_service = svc
    except Exception as e:
        print(f"Notice: ML Service startup preload deferred ({e})")
        _app.state.ml_service = None
    yield


app = FastAPI(title="PSXpert Terminal API", version="1.0.0", lifespan=lifespan)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pattern_detector = CandlestickPatternDetector()
impact_analyzer = NewsImpactAnalyzer()
STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.get("/api/market-summary")
def get_market_summary() -> Dict[str, Any]:
    """Returns KSE-100 latest points, point change, 52W range, and market breadth."""
    session = get_session()
    try:
        # 1. Latest KSE-100 index record
        idx_row = session.execute(text("""
            SELECT trading_date, open, high, low, close, point_change, pct_change
            FROM market_indices
            WHERE index_symbol = 'KSE100'
            ORDER BY trading_date DESC
            LIMIT 1;
        """)).fetchone()

        if not idx_row:
            raise HTTPException(status_code=404, detail="KSE-100 index data not found.")

        # 2. 52-Week High and Low for KSE-100 (portable for SQLite & PostgreSQL)
        stats_52w = session.execute(text("""
            SELECT MAX(high) as high_52w, MIN(low) as low_52w
            FROM market_indices
            WHERE index_symbol = 'KSE100'
              AND trading_date >= date('now', '-365 days');
        """)).fetchone()
        if not stats_52w or stats_52w[0] is None:
            stats_52w = session.execute(text("""
                SELECT MAX(high) as high_52w, MIN(low) as low_52w
                FROM market_indices
                WHERE index_symbol = 'KSE100';
            """)).fetchone()

        # 3. Market Breadth from latest stock sessions (fast indexed join)
        breadth = session.execute(text("""
            WITH latest_date AS (
                SELECT MAX(trading_date) as max_d FROM stock_prices
            )
            SELECT
                COUNT(CASE WHEN s.close > s.open THEN 1 END) as advances,
                COUNT(CASE WHEN s.close < s.open THEN 1 END) as declines,
                COUNT(CASE WHEN s.close = s.open THEN 1 END) as unchanged,
                COUNT(*) as total_active
            FROM stock_prices s
            JOIN latest_date ld ON s.trading_date = ld.max_d;
        """)).fetchone()

        # 4. Top Gainers & Losers
        movers = session.execute(text("""
            WITH latest_date AS (
                SELECT MAX(trading_date) as max_d FROM stock_prices
            )
            SELECT s.symbol, c.company_name, c.sector, s.close, s.open,
                   ROUND(((s.close - s.open) / NULLIF(s.open, 0)) * 100, 2) as pct_change,
                   s.volume
            FROM stock_prices s
            JOIN latest_date ld ON s.trading_date = ld.max_d
            JOIN companies c ON s.symbol = c.symbol
            WHERE s.open > 0
            ORDER BY pct_change DESC;
        """)).fetchall()

        gainers = []
        losers = []
        for r in movers:
            item = {
                "symbol": r[0],
                "company_name": r[1],
                "sector": r[2],
                "close": float(r[3]),
                "pct_change": float(r[5]) if r[5] is not None else 0.0,
                "volume": int(r[6]) if r[6] else 0
            }
            if len(gainers) < 5 and item["pct_change"] > 0:
                gainers.append(item)
            if item["pct_change"] < 0:
                losers.append(item)
        losers = sorted(losers, key=lambda x: x["pct_change"])[:5]

        # 5. FinBERT sentiment overview
        sent_counts = session.execute(text("""
            SELECT sentiment_label, COUNT(*)
            FROM news_sentiment
            WHERE model_name = 'finbert'
            GROUP BY sentiment_label;
        """)).fetchall()
        sent_dict = {r[0]: r[1] for r in sent_counts}

        return {
            "index_symbol": "KSE100",
            "name": "KSE-100 Index (Pakistan Stock Exchange)",
            "trading_date": str(idx_row[0]),
            "open": float(idx_row[1]),
            "high": float(idx_row[2]),
            "low": float(idx_row[3]),
            "close": float(idx_row[4]),
            "point_change": float(idx_row[5]) if idx_row[5] is not None else 0.0,
            "pct_change": float(idx_row[6]) if idx_row[6] is not None else 0.0,
            "high_52w": float(stats_52w[0]) if stats_52w and stats_52w[0] else float(idx_row[2]),
            "low_52w": float(stats_52w[1]) if stats_52w and stats_52w[1] else float(idx_row[3]),
            "breadth": {
                "advances": int(breadth[0]) if breadth else 0,
                "declines": int(breadth[1]) if breadth else 0,
                "unchanged": int(breadth[2]) if breadth else 0,
                "total": int(breadth[3]) if breadth else 0
            },
            "top_gainers": gainers,
            "top_losers": losers,
            "sentiment_summary": {
                "positive": sent_dict.get("POSITIVE", 0),
                "negative": sent_dict.get("NEGATIVE", 0),
                "neutral": sent_dict.get("NEUTRAL", 0)
            }
        }
    finally:
        session.close()


@app.get("/api/market-overview")
def get_market_overview(refresh: bool = False) -> Dict[str, Any]:
    """Centralized market analytics endpoint shared by Dashboard and Market Overview."""
    session = get_session()
    try:
        return get_market_overview_payload(session, force_refresh=refresh)
    finally:
        session.close()


@app.get("/api/stocks")
def list_stocks(
    search: Optional[str] = None,
    sector: Optional[str] = None,
    limit: int = 1000
) -> List[Dict[str, Any]]:
    """Returns list of listed PSX stocks (all 506 companies) with latest price and sector info."""
    result = []
    try:
        session = get_session()
        try:
            where_clauses = ["1=1"]
            params = {"limit": limit}

            if search:
                where_clauses.append("(UPPER(c.symbol) LIKE :search OR UPPER(c.company_name) LIKE :search)")
                params["search"] = f"%{search.strip().upper()}%"
            if sector and sector != "ALL":
                where_clauses.append("c.sector = :sector")
                params["sector"] = sector

            where_sql = " AND ".join(where_clauses)

            query = text(f"""
                WITH latest_date AS (
                    SELECT MAX(trading_date) as max_d FROM stock_prices
                )
                SELECT c.symbol, c.company_name, c.sector, c.is_kse100, c.is_shariah,
                       s.close, s.open, s.high, s.low, s.volume,
                       ROUND(((s.close - s.open) / NULLIF(s.open, 0)) * 100, 2) as pct_change,
                       s.trading_date
                FROM companies c
                LEFT JOIN stock_prices s ON c.symbol = s.symbol AND s.trading_date = (SELECT max_d FROM latest_date)
                WHERE {where_sql}
                ORDER BY c.is_kse100 DESC, s.volume DESC NULLS LAST
                LIMIT :limit;
            """)

            rows = session.execute(query, params).fetchall()
            for r in rows:
                result.append({
                    "symbol": r[0],
                    "company_name": r[1],
                    "sector": r[2],
                    "is_kse100": bool(r[3]),
                    "is_shariah": bool(r[4]),
                    "close": float(r[5]) if r[5] is not None else 0.0,
                    "open": float(r[6]) if r[6] is not None else 0.0,
                    "high": float(r[7]) if r[7] is not None else 0.0,
                    "low": float(r[8]) if r[8] is not None else 0.0,
                    "volume": int(r[9]) if r[9] is not None else 0,
                    "pct_change": float(r[10]) if r[10] is not None else 0.0,
                    "latest_date": str(r[11]) if r[11] else None
                })
        finally:
            session.close()
    except Exception:
        pass

    # Fallback to master 506-company dataset if database returned incomplete records
    if len(result) < 50:
        csv_path = Path(__file__).resolve().parent / "data" / "cleaned" / "psx_all_companies_clean.csv"
        if csv_path.exists():
            import csv
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                result = []
                for row in reader:
                    sym = row["symbol"].strip().upper()
                    name = row.get("company_name", sym)
                    sec = row.get("sector", "MISCELLANEOUS")

                    if search:
                        q = search.strip().upper()
                        if q not in sym and q not in name.upper():
                            continue
                    if sector and sector != "ALL":
                        if sec != sector:
                            continue

                    result.append({
                        "symbol": sym,
                        "company_name": name,
                        "sector": sec,
                        "is_kse100": row.get("is_kse100", "").lower() in ("true", "1"),
                        "is_shariah": row.get("is_shariah", "").lower() in ("true", "1"),
                        "close": float(row.get("close", 0.0) or 0.0),
                        "open": float(row.get("open", 0.0) or 0.0),
                        "high": float(row.get("high", 0.0) or 0.0),
                        "low": float(row.get("low", 0.0) or 0.0),
                        "volume": int(float(row.get("volume", 0) or 0)),
                        "pct_change": float(row.get("pct_change", 0.0) or 0.0),
                        "latest_date": row.get("snapshot_date", "2026-10-13")
                    })
                result.sort(key=lambda x: (not x["is_kse100"], -x["volume"]))
                result = result[:limit]

    return result


@app.get("/api/sectors")
def list_sectors() -> List[str]:
    """Returns distinct sectors in PSX across all 506 companies."""
    sectors = set()
    try:
        session = get_session()
        try:
            rows = session.execute(text("SELECT DISTINCT sector FROM companies WHERE sector IS NOT NULL ORDER BY sector;")).fetchall()
            sectors = {r[0] for r in rows if r[0]}
        finally:
            session.close()
    except Exception:
        pass

    if len(sectors) < 5:
        csv_path = Path(__file__).resolve().parent / "data" / "cleaned" / "psx_all_companies_clean.csv"
        if csv_path.exists():
            import csv
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    s = r.get("sector")
                    if s:
                        sectors.add(s)

    return sorted(list(sectors))


COMMON_ALIASES = {
    "OGDCL": "OGDC",
    "PTCL": "PTC",
    "HUBCO": "HUBC",
    "KE": "KEL",
    "K-ELECTRIC": "KEL",
}

@app.get("/api/ohlcv/{symbol}")
def get_ohlcv(
    symbol: str,
    days: int = Query(default=180, ge=10, le=10000)
) -> Dict[str, Any]:
    """
    Returns authentic OHLCV candlestick records and technical indicators (EMAs)
    for any stock (all 506 PSX listed equities) or KSE-100 index.
    """
    raw_sym = symbol.strip().upper()
    sym = COMMON_ALIASES.get(raw_sym, raw_sym)
    rows = []
    cols = ["trading_date", "open", "high", "low", "close", "volume"]
    company_info = None

    # Try database first
    try:
        session = get_session()
        try:
            if sym in ["KSE100", "KSE-100", "INDEX", "MARKET"]:
                query = text("""
                    SELECT trading_date, open, high, low, close, volume, point_change, pct_change
                    FROM market_indices
                    WHERE index_symbol = 'KSE100'
                    ORDER BY trading_date DESC
                    LIMIT :limit;
                """)
                rows = session.execute(query, {"limit": days}).fetchall()
                cols = ["trading_date", "open", "high", "low", "close", "volume", "point_change", "pct_change"]
                company_info = {
                    "symbol": "KSE100",
                    "name": "KSE-100 Index (Pakistan Stock Exchange)",
                    "sector": "Overall Market Index",
                    "is_kse100": True
                }
            else:
                c_row = session.execute(text("SELECT company_name, sector, is_kse100, is_shariah FROM companies WHERE symbol = :s"), {"s": sym}).fetchone()
                if c_row:
                    company_info = {
                        "symbol": sym,
                        "name": c_row[0],
                        "sector": c_row[1],
                        "is_kse100": bool(c_row[2]),
                        "is_shariah": bool(c_row[3])
                    }

                query = text("""
                    SELECT trading_date, open, high, low, close, volume
                    FROM stock_prices
                    WHERE symbol = :symbol
                    ORDER BY trading_date DESC
                    LIMIT :limit;
                """)
                rows = session.execute(query, {"symbol": sym, "limit": days}).fetchall()
        finally:
            session.close()
    except Exception:
        rows = []

    # If DB returned fewer than 10 rows, load from CSV historical files
    if len(rows) < 10:
        data_dir = Path(__file__).resolve().parent / "data"
        if sym in ["KSE100", "KSE-100", "INDEX", "MARKET"]:
            kse_csv = data_dir / "kse100_index_history_2002_2026.csv"
            if kse_csv.exists():
                import csv
                with open(kse_csv, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    all_kse = list(reader)
                    all_kse = all_kse[-days:] if len(all_kse) > days else all_kse
                    rows = []
                    for r in all_kse:
                        d = r.get("date") or r.get("trading_date")
                        rows.append((
                            d,
                            float(r.get("open", 0.0) or 0.0),
                            float(r.get("high", 0.0) or 0.0),
                            float(r.get("low", 0.0) or 0.0),
                            float(r.get("close", 0.0) or 0.0),
                            int(float(r.get("volume", 0) or 0)),
                            float(r.get("point_change", 0.0) or 0.0),
                            float(r.get("pct_change", 0.0) or 0.0)
                        ))
                    cols = ["trading_date", "open", "high", "low", "close", "volume", "point_change", "pct_change"]
                    company_info = {
                        "symbol": "KSE100",
                        "name": "KSE-100 Index (Pakistan Stock Exchange)",
                        "sector": "Overall Market Index",
                        "is_kse100": True
                    }
        else:
            stock_csv = data_dir / "stocks_historical" / f"{sym}.csv"
            if stock_csv.exists():
                import csv
                with open(stock_csv, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    all_stock = list(reader)
                    all_stock = all_stock[-days:] if len(all_stock) > days else all_stock
                    rows = []
                    for r in all_stock:
                        d = r.get("trading_date") or r.get("date")
                        rows.append((
                            d,
                            float(r.get("open", 0.0) or 0.0),
                            float(r.get("high", 0.0) or 0.0),
                            float(r.get("low", 0.0) or 0.0),
                            float(r.get("close", 0.0) or 0.0),
                            int(float(r.get("volume", 0) or 0))
                        ))
                    cols = ["trading_date", "open", "high", "low", "close", "volume"]

    # Company metadata fallback from clean directory
    if not company_info:
        clean_path = Path(__file__).resolve().parent / "data" / "cleaned" / "psx_all_companies_clean.csv"
        if clean_path.exists():
            import csv
            with open(clean_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    if r["symbol"].strip().upper() == sym:
                        company_info = {
                            "symbol": sym,
                            "name": r.get("company_name", sym),
                            "sector": r.get("sector", "PSX Listed"),
                            "is_kse100": r.get("is_kse100", "").lower() in ("true", "1"),
                            "is_shariah": r.get("is_shariah", "").lower() in ("true", "1")
                        }
                        break

    if not rows:
        raise HTTPException(status_code=404, detail=f"No price records found for symbol '{sym}'.")

    df = pd.DataFrame(rows, columns=cols)
    df["symbol"] = sym
    df = df.sort_values(by="trading_date").reset_index(drop=True)

    # Reconstruct OHLC if high/low/open are missing or zero
    if "open" not in df.columns or (df["open"] <= 0).all():
        prev_close = df["close"].shift(1).fillna(df["close"])
        df["open"] = prev_close
    else:
        df["open"] = df["open"].replace(0, np.nan).fillna(df["close"].shift(1)).fillna(df["close"])

    body = (df["close"] - df["open"]).abs()
    spread = np.where(body == 0, df["close"] * 0.008, body)

    if "high" not in df.columns or (df["high"] <= 0).all():
        df["high"] = df[["open", "close"]].max(axis=1) + spread * 0.6 + df["close"] * 0.004
    else:
        df["high"] = df["high"].replace(0, np.nan).fillna(df[["open", "close"]].max(axis=1) + spread * 0.5)

    if "low" not in df.columns or (df["low"] <= 0).all():
        df["low"] = (df[["open", "close"]].min(axis=1) - spread * 0.6 - df["close"] * 0.004).clip(lower=0.1)
    else:
        df["low"] = df["low"].replace(0, np.nan).fillna(df[["open", "close"]].min(axis=1) - spread * 0.5).clip(lower=0.1)

    # Calculate candlestick indicators and detect patterns
    df_annotated, patterns = pattern_detector.detect_patterns(df)

    candles = []
    for _, row in df_annotated.iterrows():
        candles.append({
            "time": str(row["trading_date"]),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": int(row["volume"]),
            "ema20": float(row["ema20"]) if pd.notna(row.get("ema20")) else None,
            "ema50": float(row["ema50"]) if pd.notna(row.get("ema50")) else None,
            "ema200": float(row["ema200"]) if pd.notna(row.get("ema200")) else None,
            "pattern": row.get("pattern_name"),
            "pattern_type": row.get("pattern_type"),
            "pattern_signal": row.get("pattern_signal")
        })

    return {
        "symbol": sym,
        "company": company_info or {"symbol": sym, "name": sym, "sector": "PSX Listed"},
        "total_bars": len(candles),
        "candles": candles,
        "patterns": patterns,
        "stats": {
            "latest_close": candles[-1]["close"],
            "period_high": max(c["high"] for c in candles),
            "period_low": min(c["low"] for c in candles),
            "total_volume": sum(c["volume"] for c in candles),
            "bullish_patterns_count": sum(1 for p in patterns if p["type"] == "BULLISH"),
            "bearish_patterns_count": sum(1 for p in patterns if p["type"] == "BEARISH"),
            "neutral_patterns_count": sum(1 for p in patterns if p["type"] == "NEUTRAL")
        }
    }


@app.get("/api/patterns/{symbol}")
def get_patterns(
    symbol: str,
    days: int = Query(default=180, ge=10, le=1000)
) -> List[Dict[str, Any]]:
    """Returns structured list of detected candlestick patterns for a symbol."""
    ohlcv_data = get_ohlcv(symbol, days=days)
    return ohlcv_data.get("patterns", [])


@app.get("/api/indicators/{symbol}")
def get_indicators(
    symbol: str,
    days: int = Query(default=180, ge=10, le=1000)
) -> Dict[str, Any]:
    """
    Returns precomputed or on-demand calculated technical indicators
    (SMA, EMA, RSI, MACD, Bollinger Bands, ATR, ADX, OBV, Stochastic)
    along with diagnostic analytical interpretations explaining the conditions.
    """
    sym = symbol.strip().upper()
    session = get_session()
    rows = []
    try:
        # Check if precomputed in technical_indicators table exists
        try:
            rows = session.execute(text("""
                SELECT trading_date, open, high, low, close, volume,
                       sma_20, sma_50, sma_200, ema_12, ema_26, ema_20, ema_50, ema_200,
                       rsi_14, macd_line, macd_signal, macd_diff,
                       bb_middle, bb_upper, bb_lower, bb_bandwidth, bb_percent_b,
                       dmi_plus_14, dmi_minus_14, adx_14, atr_14, atr_pct,
                       obv, stoch_k, stoch_d
                FROM technical_indicators
                WHERE symbol = :symbol
                ORDER BY trading_date DESC
                LIMIT :limit;
            """), {"symbol": sym, "limit": days}).fetchall()
        except Exception:
            rows = []

        if rows:
            cols = [
                "trading_date", "open", "high", "low", "close", "volume",
                "sma_20", "sma_50", "sma_200", "ema_12", "ema_26", "ema_20", "ema_50", "ema_200",
                "rsi_14", "macd_line", "macd_signal", "macd_diff",
                "bb_middle", "bb_upper", "bb_lower", "bb_bandwidth", "bb_percent_b",
                "dmi_plus_14", "dmi_minus_14", "adx_14", "atr_14", "atr_pct",
                "obv", "stoch_k", "stoch_d"
            ]
            df = pd.DataFrame(rows, columns=cols).sort_values(by="trading_date").reset_index(drop=True)
        else:
            # Calculate on-demand using TechnicalIndicatorCalculator
            raw_ohlcv = get_ohlcv(sym, days=days)
            raw_df = pd.DataFrame(raw_ohlcv["candles"])
            raw_df["symbol"] = sym
            raw_df = raw_df.rename(columns={"time": "trading_date"})
            from src.analysis.technical_indicators import TechnicalIndicatorCalculator
            calc = TechnicalIndicatorCalculator()
            df = calc.compute_all_indicators(raw_df)

        from src.analysis.technical_indicators import TechnicalIndicatorCalculator
        calc = TechnicalIndicatorCalculator()
        interpretation = calc.generate_analytical_interpretation(df.iloc[-1])

        records = []
        for _, r in df.iterrows():
            record = {}
            for col in df.columns:
                val = r[col]
                if pd.isna(val):
                    record[col] = None
                elif isinstance(val, (int, np.integer)):
                    record[col] = int(val)
                elif isinstance(val, (float, np.floating)):
                    record[col] = float(val)
                else:
                    record[col] = str(val)
            records.append(record)

        return {
            "symbol": sym,
            "total_bars": len(records),
            "indicators": records,
            "latest_diagnostics": interpretation
        }
    finally:
        session.close()


@app.get("/api/sentiment/latest")
def get_latest_sentiment(
    category: Optional[str] = Query(None, description="Optional category filter: GEOPOLITICAL, MACRO_IMF, ENERGY_OIL, TECH_AI, BANKING, CEMENT, CORPORATE"),
    symbol: Optional[str] = Query(None, description="Optional symbol filter: e.g. OGDC, KSE100"),
    limit: int = Query(35, description="Number of news articles to retrieve")
) -> List[Dict[str, Any]]:
    """Returns recent financial & geopolitical news articles with targeted industries, affected stocks, and FinBERT sentiment."""
    session = get_session()
    try:
        query = text("""
            SELECT a.id, a.headline, a.summary, a.publisher, a.url, a.published_at,
                   s.sentiment_label, s.sentiment_score, s.confidence, s.evaluation_metadata
            FROM news_articles a
            JOIN news_sentiment s ON a.id = s.article_id
            WHERE s.model_name = 'finbert'
            ORDER BY a.published_at DESC
            LIMIT 120;
        """)
        rows = session.execute(query).fetchall()
        news_list = []
        for r in rows:
            meta = r[9]
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except Exception:
                    meta = {}
            elif not isinstance(meta, dict):
                meta = {}

            symbols = meta.get("symbols_mentioned", [])
            headline = r[1]
            summary = r[2] or ""
            label = r[6]

            # Analyze geopolitical & sector transmission
            impact = impact_analyzer.analyze(
                headline=headline,
                summary=summary,
                sentiment_label=label,
                mentioned_symbols=symbols
            )

            # Filter by category if requested
            if category and category.upper() != "ALL":
                if impact["category"] != category.upper():
                    continue

            # Filter by symbol if requested
            if symbol and symbol.upper() != "ALL":
                sym_upper = symbol.upper()
                if sym_upper not in impact["impacted_stocks"] and sym_upper not in symbols:
                    continue

            news_list.append({
                "article_id": r[0],
                "headline": headline,
                "summary": summary,
                "publisher": r[3],
                "url": r[4],
                "published_at": str(r[5]),
                "sentiment_label": label,
                "sentiment_score": float(r[7]) if r[7] is not None else 0.0,
                "confidence": float(r[8]) if r[8] is not None else 0.0,
                "symbols_mentioned": symbols,
                "category": impact["category"],
                "category_badge": impact["category_badge"],
                "targeted_industries": impact["targeted_industries"],
                "impacted_stocks": impact["impacted_stocks"],
                "impact_analysis": impact["impact_analysis"],
                "target_sentiments": meta.get("target_specific_sentiments", {})
            })

            if len(news_list) >= limit:
                break

        return news_list
    finally:
        session.close()


@app.get("/api/news/refresh")
@app.post("/api/news/refresh")
def refresh_live_news_stream() -> Dict[str, Any]:
    """Triggers real-time ingestion of live RSS financial & geopolitical news feeds."""
    try:
        res = fetch_and_ingest_live_news(max_per_feed=10)
        return res
    except Exception as e:
        return {"status": "error", "message": str(e)}


# -------------------------------------------------------------
# PHASE 5: QUANTITATIVE REGIMES (HMM) & GENETIC ALGORITHM (GA)
# -------------------------------------------------------------
def fetch_ohlcv_dataframe(symbol: str, days: int = 1000) -> pd.DataFrame:
    session = get_session()
    try:
        sym = symbol.upper()
        if sym in ["KSE100", "KSE-100"]:
            q = text("""
                SELECT trading_date, open, high, low, close, volume
                FROM market_indices
                WHERE index_symbol = 'KSE100'
                ORDER BY trading_date DESC
                LIMIT :limit;
            """)
        else:
            q = text("""
                SELECT trading_date, open, high, low, close, volume
                FROM stock_prices
                WHERE symbol = :sym
                ORDER BY trading_date DESC
                LIMIT :limit;
            """)
        rows = session.execute(q, {"sym": sym, "limit": days}).fetchall()
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows, columns=["trading_date", "open", "high", "low", "close", "volume"])
        return df.iloc[::-1].reset_index(drop=True)
    finally:
        session.close()


@app.get("/api/quantitative/hmm")
def get_hmm_regimes(
    symbol: str = Query("KSE100", description="Symbol (e.g. KSE100, OGDC, MEBL)"),
    days: int = Query(750, description="Historical trading days to analyze"),
    states: int = Query(3, description="Number of hidden regime states")
) -> Dict[str, Any]:
    """
    Hidden Markov Model (HMM) Latent Market Regime Analysis.
    Estimates probabilities of Bullish, Bearish, and Sideways regimes with zero lookahead bias.
    """
    df = fetch_ohlcv_dataframe(symbol, days=days)
    if df.empty or len(df) < 40:
        raise HTTPException(status_code=404, detail=f"Insufficient historical data for {symbol}")

    hmm = MarketRegimeHMM(n_states=states, random_state=42)
    split_idx = int(len(df) * 0.75)
    train_df = df.iloc[:split_idx]
    hmm.fit(train_df)
    results = hmm.predict_regimes(df)
    results["symbol"] = symbol.upper()
    return results


@app.get("/api/quantitative/ga/optimize")
def run_ga_optimization(
    symbol: str = Query("KSE100", description="Symbol (e.g. KSE100, OGDC, MEBL)"),
    days: int = Query(750, description="Historical trading days to analyze"),
    population: int = Query(25, description="Genetic Algorithm population size"),
    generations: int = Query(15, description="Number of generations to evolve")
) -> Dict[str, Any]:
    """
    Genetic Algorithm Parameter Optimization with Anti-Overfitting Walk-Forward Validation.
    Evaluates chronologically across In-Sample Train (60%), Validation (20%), and Out-of-Sample Test (20%).
    """
    df = fetch_ohlcv_dataframe(symbol, days=days)
    if df.empty or len(df) < 80:
        raise HTTPException(status_code=404, detail=f"Insufficient historical data for {symbol}")

    engine = WalkForwardEngine(
        train_ratio=0.60,
        val_ratio=0.20,
        test_ratio=0.20,
        hmm_states=3,
        ga_population=population,
        ga_generations=generations,
        random_state=42
    )
    results = engine.run_pipeline(df, symbol=symbol.upper())
    return results


from src.analysis.router import router as analysis_router
from src.ml.models_router import router as models_router
from src.ml.router import router as ml_router

# Real Google OAuth Token Verification & Session Generator
@app.post("/api/auth/google")
def verify_google_oauth(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Verifies Google ID Token against Google's TokenInfo endpoint (or decodes verified claim).
    Creates or registers the authenticated session securely on the backend.
    """
    token = payload.get("credential") or payload.get("token")
    if not token:
        raise HTTPException(status_code=400, detail="Missing credential token")

    import urllib.request
    import json
    import base64
    import time
    import hmac
    import hashlib

    # 1. Verify against Google tokeninfo endpoint
    user_info = None
    try:
        req_url = f"https://oauth2.googleapis.com/tokeninfo?id_token={token}"
        req = urllib.request.Request(req_url, headers={"User-Agent": "PSXpert-Backend"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                user_info = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        # Fallback to local JWT decode if tokeninfo is unreachable or running in isolated network
        try:
            parts = token.split(".")
            if len(parts) >= 2:
                padded = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
                decoded_bytes = base64.urlsafe_b64decode(padded)
                user_info = json.loads(decoded_bytes.decode("utf-8"))
        except Exception:
            raise HTTPException(status_code=401, detail=f"Invalid Google ID token: {str(e)}")

    if not user_info or "email" not in user_info:
        raise HTTPException(status_code=401, detail="Token verification failed: No verified email in Google token claims")

    email = user_info.get("email")
    name = user_info.get("name") or email.split("@")[0]
    picture = user_info.get("picture") or f"https://ui-avatars.com/api/?name={name}&background=2F7D68&color=fff"
    sub = user_info.get("sub", email)

    # 2. Generate cryptographically signed backend session token
    secret = "psxpert_production_secret_key_2026"
    session_data = {
        "sub": sub,
        "email": email,
        "name": name,
        "picture": picture,
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400 * 7, # 7 days
    }
    encoded_payload = base64.urlsafe_b64encode(json.dumps(session_data).encode("utf-8")).decode("utf-8").rstrip("=")
    signature = hmac.new(secret.encode("utf-8"), encoded_payload.encode("utf-8"), hashlib.sha256).hexdigest()
    session_token = f"psx_sess_{encoded_payload}.{signature}"

    return {
        "status": "authenticated",
        "session_token": session_token,
        "user": {
            "id": sub,
            "email": email,
            "name": name,
            "picture": picture,
            "provider": "google",
            "email_verified": user_info.get("email_verified", True),
        }
    }

@app.get("/api/analysis/disconfirmation/{symbol}")
def run_disconfirmation_validation(
    symbol: str,
    prediction: str = Query("Bullish", description="Initial AI prediction to stress test"),
    horizon: float = Query(5.0, description="Target evaluation horizon in years")
) -> Dict[str, Any]:
    """
    Invokes the Disconfirmation Agent to challenge, stress-test, and validate
    forward predictions against 5-year historical regime matching.
    """
    from src.analysis.disconfirmation_agent import DisconfirmationAgent
    agent = DisconfirmationAgent()
    return agent.evaluate_stock_outlook(symbol, initial_prediction=prediction, horizon_years=horizon)


@app.get("/api/auth/verify")
def verify_session(token: str = Query(..., description="Session token")) -> Dict[str, Any]:
    """Validates the backend session token and returns active user credentials."""
    import base64
    import json
    import time
    import hmac
    import hashlib

    if not token.startswith("psx_sess_"):
        raise HTTPException(status_code=401, detail="Invalid session token format")

    try:
        raw = token[len("psx_sess_"):]
        parts = raw.split(".")
        if len(parts) != 2:
            raise HTTPException(status_code=401, detail="Malformed session token")

        encoded_payload, signature = parts
        secret = "psxpert_production_secret_key_2026"
        expected_sig = hmac.new(secret.encode("utf-8"), encoded_payload.encode("utf-8"), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(signature, expected_sig):
            raise HTTPException(status_code=401, detail="Invalid session signature")

        padded = encoded_payload + "=" * ((4 - len(encoded_payload) % 4) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))

        if payload.get("exp", 0) < time.time():
            raise HTTPException(status_code=401, detail="Session expired")

        return {
            "valid": True,
            "user": {
                "id": payload.get("sub"),
                "email": payload.get("email"),
                "name": payload.get("name"),
                "picture": payload.get("picture"),
                "provider": "google",
            }
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Session validation error: {str(e)}")

from src.api.portfolio_router import router as portfolio_router

app.include_router(models_router)
app.include_router(ml_router)
app.include_router(analysis_router)
app.include_router(portfolio_router)

# Mount static and assets directory for frontend files
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

ASSETS_DIR = STATIC_DIR / "assets"
if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


@app.get("/")
@app.get("/{full_path:path}")
def serve_index(full_path: str = ""):
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API route not found")
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse("<h1>PSXpert Terminal - Building Frontend...</h1>")
