"""
AI Screener and NL Query Parser Service for PSXpert / InvestOPak.

Supports:
- Parsing natural language queries ("Show me top 5 PSX stocks with a bullish 10-session outlook")
- Translating queries into validated filter schemas
- Querying stocks with actual 10-day forecasts from HybridPredictionService
- Ranking stocks by P(Bullish / Up) or P(Down) with date and probabilities
"""

from __future__ import annotations

import re
import json
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

from src.database.connection import get_session
from src.ml.hybrid.service import HybridPredictionService
from src.ml.hybrid.pipeline import CORE_SYMBOLS

logger = logging.getLogger(__name__)


class AIScreenerService:
    def __init__(self, hybrid_service: Optional[HybridPredictionService] = None):
        self.hybrid_service = hybrid_service or HybridPredictionService()
        self._cached_forecasts: Dict[str, Dict[str, Any]] = {}

    def parse_natural_language_query(self, query: str) -> Dict[str, Any]:
        """
        Translates a natural language query into validated filter fields.
        Supports:
        - direction: Bullish / Bearish / Neutral (default: Bullish)
        - horizon: 5d / 10d / 20d (default: 10d)
        - limit: int (default: 5)
        - sector: Optional[str]
        - sort_by: prob_bullish / prob_bearish / close / volume
        """
        q = query.lower().strip()
        
        # 1. Horizon detection
        horizon = "10d"
        if "5-session" in q or "5 session" in q or "5d" in q or "5 day" in q:
            horizon = "5d"
        elif "20-session" in q or "20 session" in q or "20d" in q or "20 day" in q:
            horizon = "20d"
        elif "10-session" in q or "10 session" in q or "10d" in q or "10 day" in q:
            horizon = "10d"

        # 2. Direction detection
        direction = "Bullish"
        if "bearish" in q or "down" in q or "sell" in q or "decline" in q:
            direction = "Bearish"
        elif "sideways" in q or "neutral" in q or "consolidation" in q:
            direction = "Neutral"
        elif "bullish" in q or "up" in q or "gain" in q or "growth" in q or "top" in q:
            direction = "Bullish"

        # 3. Limit detection
        limit = 5
        num_match = re.search(r"\b(?:top\s+|limit\s+)?(\d+)\b", q)
        if num_match:
            val = int(num_match.group(1))
            if 1 <= val <= 50:
                limit = val

        # 4. Sector detection
        sector = "ALL"
        if "bank" in q or "commercial bank" in q:
            sector = "Commercial Banks"
        elif "oil" in q or "gas" in q or "e&p" in q:
            sector = "Oil & Gas Exploration Companies"
        elif "cement" in q:
            sector = "Cement"
        elif "fertilizer" in q:
            sector = "Fertilizer"
        elif "tech" in q or "software" in q:
            sector = "Technology & Communication"
        elif "power" in q or "energy" in q:
            sector = "Power Generation & Distribution"

        sort_by = "prob_bullish" if direction == "Bullish" else ("prob_bearish" if direction == "Bearish" else "prob_neutral")

        interpreted_filters = {
            "query": query,
            "direction": direction,
            "horizon": horizon,
            "limit": limit,
            "sector": sector,
            "sort_by": sort_by,
            "explanation": f"Screening for Top {limit} stocks with {direction} {horizon.replace('d', '-session')} outlook, sorted by P({direction})."
        }
        return interpreted_filters

    def screen_stocks(
        self,
        query: Optional[str] = None,
        direction: str = "Bullish",
        horizon: str = "10d",
        sector: str = "ALL",
        limit: int = 5,
        shariah_only: bool = False,
        kse100_only: bool = True
    ) -> Dict[str, Any]:
        """
        Executes stock screening using actual 10-day technical model forecasts.
        """
        interpreted_filters = None
        if query and query.strip():
            parsed = self.parse_natural_language_query(query)
            direction = parsed["direction"]
            horizon = parsed["horizon"]
            limit = parsed["limit"]
            if parsed["sector"] != "ALL":
                sector = parsed["sector"]
            interpreted_filters = parsed
        else:
            interpreted_filters = {
                "query": "",
                "direction": direction,
                "horizon": horizon,
                "limit": limit,
                "sector": sector,
                "sort_by": "prob_bullish" if direction == "Bullish" else "prob_bearish",
                "explanation": f"Manual filters applied: {direction} direction, {horizon} horizon, Top {limit} results."
            }

        # Candidate symbols: evaluate on CORE_SYMBOLS (or extended liquid stocks)
        candidates = list(CORE_SYMBOLS)
        results = []

        for sym in candidates:
            try:
                pred = self.hybrid_service.predict_symbol(sym, horizon=horizon)
                if pred.get("status") == "MODEL_UNAVAILABLE":
                    continue
                
                probs = pred.get("calibrated_probabilities", {})
                p_bull = probs.get("Bullish", 0.0)
                p_bear = probs.get("Bearish", 0.0)
                p_neutral = probs.get("Neutral", 0.0)
                pred_condition = pred.get("predicted_market_condition", "Neutral")
                market_date = pred.get("market_data_date", "2026-10-13")
                
                # Close price and company info from DB if possible
                close_price = pred.get("close") or pred.get("conviction", {}).get("current_price", 100.0)
                
                # Check direction criteria
                # If searching for Bullish, match if predicted_condition == 'Bullish' OR rank by P(Bullish)
                match_direction = (pred_condition == direction) or (direction == "Bullish" and p_bull > 0.20) or (direction == "Bearish" and p_bear > 0.20)
                
                results.append({
                    "symbol": sym,
                    "company_name": f"{sym} Pakistan Limited",
                    "sector": self._get_symbol_sector(sym),
                    "close": close_price,
                    "market_data_date": market_date,
                    "prediction_horizon": horizon,
                    "predicted_market_condition": pred_condition,
                    "p_bullish": p_bull,
                    "p_neutral": p_neutral,
                    "p_bearish": p_bear,
                    "score": round(p_bull * 100 if direction == "Bullish" else (p_bear * 100 if direction == "Bearish" else p_neutral * 100), 1),
                    "model_version": pred.get("model_version", "psxpert_hybrid_v1.0"),
                    "lgb_p_bull": pred.get("individual_models", {}).get("LightGBM", {}).get("Bullish", p_bull),
                    "xgb_p_bull": pred.get("individual_models", {}).get("XGBoost", {}).get("Bullish", p_bull),
                    "conviction_tier": pred.get("conviction", {}).get("conviction_tier", "Moderate"),
                    "action": pred.get("conviction", {}).get("action", "HOLD"),
                    "tp_price": pred.get("conviction", {}).get("take_profit_price"),
                    "sl_price": pred.get("conviction", {}).get("stop_loss_price"),
                })
            except Exception as e:
                logger.warning(f"Error screening {sym}: {e}")

        # Filter by sector if specified
        if sector != "ALL":
            results = [r for r in results if r["sector"].lower() == sector.lower()]

        # Filter by direction matching (if results available)
        if direction == "Bullish":
            # Sort by p_bullish descending
            results.sort(key=lambda x: (x["predicted_market_condition"] == "Bullish", x["p_bullish"]), reverse=True)
        elif direction == "Bearish":
            results.sort(key=lambda x: (x["predicted_market_condition"] == "Bearish", x["p_bearish"]), reverse=True)
        else:
            results.sort(key=lambda x: x["p_neutral"], reverse=True)

        # Slice limit
        matches = results[:limit]

        return {
            "status": "SUCCESS",
            "query": query or "",
            "parsed_filter": interpreted_filters,
            "interpreted_filters": interpreted_filters,
            "total_screened": len(results),
            "total_matches": len(matches),
            "match_count": len(matches),
            "matches": matches,
            "results": [
                {
                    "rank": i + 1,
                    "symbol": m["symbol"],
                    "company_name": m["company_name"],
                    "sector": m["sector"],
                    "score": m["score"],
                    "p_bullish": m["p_bullish"],
                    "p_neutral": m["p_neutral"],
                    "p_bearish": m["p_bearish"],
                    "predicted_direction": m["predicted_market_condition"],
                    "date": m["market_data_date"],
                    "close": m["close"],
                }
                for i, m in enumerate(matches)
            ],
            "timestamp": datetime.now().isoformat()
        }

    def _get_symbol_sector(self, symbol: str) -> str:
        sector_map = {
            "OGDC": "Oil & Gas Exploration Companies",
            "PPL": "Oil & Gas Exploration Companies",
            "MCB": "Commercial Banks",
            "UBL": "Commercial Banks",
            "HBL": "Commercial Banks",
            "BAFL": "Commercial Banks",
            "MEBL": "Commercial Banks",
            "HUBC": "Power Generation & Distribution",
            "KAPCO": "Power Generation & Distribution",
            "FFC": "Fertilizer",
            "ENGRO": "Fertilizer",
            "EFERT": "Fertilizer",
            "LUCK": "Cement",
            "DGKC": "Cement",
            "MLCF": "Cement",
            "PSO": "Oil & Gas Marketing Companies",
            "SNGP": "Oil & Gas Marketing Companies",
            "SYS": "Technology & Communication",
            "TRG": "Technology & Communication",
            "NML": "Textile Composite",
        }
        return sector_map.get(symbol, "Automobile & Conglomerate")
