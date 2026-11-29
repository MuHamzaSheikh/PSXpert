"""
FastAPI Router for InvestOPak / PSXpert Hybrid AI Prediction Architecture.

Exposes versioned endpoints:
- GET /api/hybrid/status
- GET /api/hybrid/predict/{symbol}
- GET /api/hybrid/models/comparison
- GET /api/hybrid/similar/{symbol}
- GET /api/hybrid/screener
- POST /api/hybrid/chat
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Query
from src.ml.hybrid.service import HybridPredictionService
from src.ml.hybrid.screener import AIScreenerService
from src.ml.hybrid.chatbot import GroundedChatbotService

router = APIRouter(prefix="/api/hybrid", tags=["Hybrid AI Prediction"])
service = HybridPredictionService()
screener_service = AIScreenerService(service)
chatbot_service = GroundedChatbotService(service, screener_service)


class ChatRequest(BaseModel):
    question: str
    symbol: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    history: Optional[List[Dict[str, str]]] = None


@router.get("/status")
def get_hybrid_status() -> Dict[str, Any]:
    """Returns deployment readiness and model inventory for the hybrid prediction system."""
    return service.get_status()


@router.get("/predict/{symbol}")
def get_hybrid_prediction(
    symbol: str,
    horizon: str = Query(default="10d", pattern="^(5d|10d|20d)$"),
    as_of_date: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """
    Returns calibrated multi-class market condition prediction, individual model breakdown,
    historical similar cases, and dynamic volatility barriers for the given stock.
    """
    res = service.predict_symbol(symbol=symbol, horizon=horizon, as_of_date=as_of_date)
    if "error" in res and res.get("status") == "MODEL_UNAVAILABLE":
        raise HTTPException(status_code=503, detail=res["error"])
    return res


@router.get("/screener")
def screen_stocks(
    query: Optional[str] = Query(default=None),
    direction: str = Query(default="Bullish"),
    horizon: str = Query(default="10d", pattern="^(5d|10d|20d)$"),
    sector: str = Query(default="ALL"),
    limit: int = Query(default=5, ge=1, le=50),
) -> Dict[str, Any]:
    """
    Executes AI stock screening using natural language or structured filters
    grounded in the verified 10-session Hybrid AI Meta-Model.
    """
    return screener_service.screen_stocks(
        query=query,
        direction=direction,
        horizon=horizon,
        sector=sector,
        limit=limit,
    )


@router.post("/chat")
def ask_chat_analyst(payload: ChatRequest) -> Dict[str, Any]:
    """
    Answers questions about stock ranking, forecast probabilities, and indicators
    grounded strictly in actual model outputs and observed technical parameters.
    """
    return chatbot_service.ask(
        question=payload.question,
        symbol=payload.symbol,
        context=payload.context,
        history=payload.history,
    )


@router.get("/models/comparison")
def get_model_comparison(
    horizon: str = Query(default="10d", pattern="^(5d|10d|20d)$"),
) -> Dict[str, Any]:
    """
    Returns empirical out-of-sample comparison across all 10 models and the 8-configuration
    ablation study on identical chronological evaluation data.
    """
    res = service.get_model_comparison(horizon=horizon)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.get("/similar/{symbol}")
def get_historical_similar_cases(
    symbol: str,
    horizon: str = Query(default="10d", pattern="^(5d|10d|20d)$"),
    k: int = Query(default=10, ge=1, le=50),
) -> Dict[str, Any]:
    """
    Retrieves the top-K historically similar market contexts for the symbol
    and their actual subsequent outcomes with strict point-in-time eligibility.
    """
    pred = service.predict_symbol(symbol=symbol, horizon=horizon)
    return {
        "symbol": symbol.upper().strip(),
        "horizon": horizon,
        "k_requested": k,
        "historical_similarity": pred.get("historical_similarity", {}),
    }
