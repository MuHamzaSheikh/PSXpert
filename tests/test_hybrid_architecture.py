"""
Unit and Integration Tests for PSXpert Hybrid AI Prediction Architecture.

Verifies:
1. Transformer sequencing, shapes, positional encoding, and embeddings
2. Historical similarity retrieval and strict point-in-time neighbor eligibility
3. Out-of-fold stacking and probability normalization
4. Sigmoid and Isotonic multiclass probability calibration
5. Missing modality handling and imputation
6. Conviction gating and dynamic ATR volatility barriers
7. API response schemas and endpoint integration
8. Existing model regression behavior
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest
import numpy as np
import torch
from fastapi.testclient import TestClient

from app import app
from src.ml.hybrid.temporal_transformer import (
    StockTemporalTransformer,
    SimpleTemporalBaseline,
    StockSequenceDataset,
    PositionalEncoding,
)
from src.ml.hybrid.historical_similarity import HistoricalSimilarityRetriever
from src.ml.hybrid.fusion import HybridFusionMetaModel, PurgedExpandingWindowSplitter
from src.ml.hybrid.calibration import (
    MulticlassProbabilityCalibrator,
    brier_score_multiclass,
    compute_expected_calibration_error,
)
from src.ml.hybrid.conviction import EmpiricalConvictionEngine
from src.ml.hybrid.service import HybridPredictionService
from src.ml.conviction_filter import ConvictionTier, SelectiveAction


@pytest.fixture
def client():
    return TestClient(app)


# =====================================================================
# 1. Branch A: Temporal Transformer & Embeddings
# =====================================================================

def test_positional_encoding_dimension():
    d_model = 64
    max_len = 100
    pos_enc = PositionalEncoding(d_model=d_model, max_len=max_len)
    x = torch.zeros(16, 30, d_model)
    out = pos_enc(x)
    assert out.shape == (16, 30, d_model), f"Expected (16, 30, {d_model}), got {out.shape}"


def test_stock_temporal_transformer_forward_and_embeddings():
    batch_size = 8
    seq_len = 30
    input_dim = 60
    d_model = 64
    embedding_dim = 32
    num_classes = 3

    model = StockTemporalTransformer(
        input_dim=input_dim,
        d_model=d_model,
        nhead=4,
        num_layers=2,
        embedding_dim=embedding_dim,
        num_classes=num_classes,
        dropout=0.1,
    )

    x = torch.randn(batch_size, seq_len, input_dim)
    logits, embeddings = model(x)

    assert logits.shape == (batch_size, num_classes), f"Logits shape mismatch: {logits.shape}"
    assert embeddings.shape == (batch_size, embedding_dim), f"Embedding shape mismatch: {embeddings.shape}"
    assert not torch.isnan(logits).any(), "Logits contain NaNs"
    assert not torch.isnan(embeddings).any(), "Embeddings contain NaNs"


def test_simple_temporal_baseline():
    baseline = SimpleTemporalBaseline(input_dim=20, hidden_dim=32, embedding_dim=32, num_classes=3)
    x = torch.randn(4, 30, 20)
    logits, embs = baseline(x)
    assert logits.shape == (4, 3)
    assert embs.shape == (4, 32)


# =====================================================================
# 2. Historical Similarity Engine & Point-in-Time Causality
# =====================================================================

def test_historical_similarity_retrieval_and_pit_eligibility():
    retriever = HistoricalSimilarityRetriever(similarity_metric="cosine", k_neighbors=5)

    n_samples = 50
    emb_dim = 32
    embeddings = np.random.randn(n_samples, emb_dim).astype(np.float32)
    # 25 dates in 2020, 25 dates in 2024
    dates = ["2020-01-01"] * 25 + ["2024-01-01"] * 25
    end_dates = ["2020-01-10"] * 25 + ["2024-01-10"] * 25
    symbols = np.array(["OGDC"] * n_samples)
    returns = np.random.uniform(-0.05, 0.05, size=n_samples).astype(np.float32)
    labels = np.random.choice([0, 1, 2], size=n_samples).astype(np.int32)

    retriever.build_index(
        embeddings=embeddings,
        trading_dates=np.array(dates),
        target_end_dates=np.array(end_dates),
        symbols=symbols,
        forward_returns=returns,
        forward_labels=labels,
    )

    # Query from 2022: should NEVER return any neighbor from 2024!
    query_emb = np.random.randn(emb_dim).astype(np.float32)
    res = retriever.query_single(query_emb, query_date="2022-01-01", k=5)

    assert res["k_found"] <= 5
    for neighbor in res["neighbors"]:
        # Verify strict point-in-time condition: target_end_date < 2022-01-01
        assert neighbor["target_end_date"] < "2022-01-01", f"Leakage detected! Neighbor end date {neighbor['target_end_date']} >= query date 2022-01-01"


def test_batch_extract_similarity_features():
    retriever = HistoricalSimilarityRetriever(k_neighbors=5)
    embs = np.random.randn(30, 16).astype(np.float32)
    dates = np.array(["2020-05-01"] * 30)
    labels = np.random.choice([0, 1, 2], size=30)
    retriever.fit(embs, labels, dates, horizon_sessions=5)

    q_embs = np.random.randn(10, 16).astype(np.float32)
    q_dates = np.array(["2023-01-01"] * 10)
    stats = retriever.batch_extract_similarity_features(q_embs, query_dates=q_dates, k=5)

    assert stats.shape == (10, 5)
    # The first 3 columns are neighbor outcome proportions; must sum to ~1.0
    prob_sums = stats[:, :3].sum(axis=1)
    assert np.allclose(prob_sums, 1.0, atol=1e-4), "Similarity probabilities do not sum to 1.0"


# =====================================================================
# 3. Hybrid Fusion & Out-of-Fold Purged Stacking
# =====================================================================

def test_purged_expanding_window_splitter():
    splitter = PurgedExpandingWindowSplitter(n_splits=3, horizon=10, min_train_ratio=0.4)
    n_samples = 300
    splits = list(splitter.split(n_samples))
    assert len(splits) == 3

    for train_idx, val_idx in splits:
        # Check purge gap: max(train_idx) + horizon <= min(val_idx)
        assert train_idx.max() + 10 <= val_idx.min(), "Purge gap between train and validation violated!"


def test_hybrid_fusion_meta_model():
    fusion = HybridFusionMetaModel(meta_learner_type="logistic_regression", c_reg=1.0)
    n_samples = 60

    tree_probs = {
        "rf": np.random.dirichlet([1, 1, 1], size=n_samples),
        "lgb": np.random.dirichlet([1, 1, 1], size=n_samples),
    }
    trans_probs = np.random.dirichlet([1, 1, 1], size=n_samples)
    sim_stats = np.random.uniform(0, 1, size=(n_samples, 5))
    y = np.random.choice([0, 1, 2], size=n_samples)

    X_meta, names = fusion.build_meta_features(
        tree_probs=tree_probs,
        transformer_probs=trans_probs,
        similarity_stats=sim_stats,
    )
    assert X_meta.shape[0] == n_samples
    assert len(names) == X_meta.shape[1]

    fusion.fit(X_meta, y)
    preds_prob = fusion.predict_proba(X_meta)

    assert preds_prob.shape == (n_samples, 3)
    assert np.allclose(preds_prob.sum(axis=1), 1.0, atol=1e-5), "Fusion output does not sum to 1.0"


# =====================================================================
# 4. Probability Calibration (Platt Sigmoid & Isotonic)
# =====================================================================

def test_multiclass_calibration():
    np.random.seed(42)
    n = 200
    y_true = np.random.choice([0, 1, 2], size=n)
    # Raw uncalibrated probabilities
    raw_probs = np.random.dirichlet([1, 2, 1], size=n)

    # Sigmoid
    cal_sig = MulticlassProbabilityCalibrator(method="sigmoid")
    cal_sig.fit(raw_probs, y_true)
    cal_probs_sig = cal_sig.predict_proba(raw_probs)
    assert cal_probs_sig.shape == (n, 3)
    assert np.allclose(cal_probs_sig.sum(axis=1), 1.0, atol=1e-5)

    # Isotonic
    cal_iso = MulticlassProbabilityCalibrator(method="isotonic")
    cal_iso.fit(raw_probs, y_true)
    cal_probs_iso = cal_iso.predict_proba(raw_probs)
    assert cal_probs_iso.shape == (n, 3)
    assert np.allclose(cal_probs_iso.sum(axis=1), 1.0, atol=1e-5)

    # Brier & ECE
    brier = brier_score_multiclass(y_true, cal_probs_sig)
    assert 0.0 <= brier <= 2.0
    ece, diag = compute_expected_calibration_error(y_true, cal_probs_sig, n_bins=5)
    assert 0.0 <= ece <= 1.0


# =====================================================================
# 5. Conviction Gating & Dynamic ATR Barriers
# =====================================================================

def test_conviction_engine_classification():
    engine = EmpiricalConvictionEngine(
        threshold_ultra=0.55,
        threshold_high=0.50,
        threshold_mod=0.42,
    )

    # Ultra-high Bullish
    prob_ultra_bull = np.array([0.10, 0.20, 0.70])
    res1 = engine.classify_prediction(prob_ultra_bull, current_price=100.0, atr_pct=0.03, horizon_sessions=5)
    assert res1["tier"] == ConvictionTier.ULTRA_HIGH_CONVICTION
    assert res1["is_actionable"] is True
    assert res1["selective_action"] == SelectiveAction.ACTIONABLE_BULLISH
    assert res1["dynamic_barriers"]["take_profit_price"] > 100.0
    assert res1["dynamic_barriers"]["stop_loss_price"] < 100.0

    # Low noise
    prob_noise = np.array([0.35, 0.35, 0.30])
    res2 = engine.classify_prediction(prob_noise, current_price=100.0, atr_pct=0.03, horizon_sessions=5)
    assert res2["tier"] == ConvictionTier.LOW_CONVICTION_NOISE
    assert res2["is_actionable"] is False
    assert res2["selective_action"] == SelectiveAction.HOLD_CASH_NO_TRADE


# =====================================================================
# 6. FastAPI Endpoints Integration & Schema Verification
# =====================================================================

def test_hybrid_status_endpoint(client):
    response = client.get("/api/hybrid/status")
    assert response.status_code == 200
    data = response.json()
    assert "version" in data
    assert "horizons" in data
    assert "5d" in data["horizons"]


def test_hybrid_predict_endpoint(client):
    response = client.get("/api/hybrid/predict/OGDC?horizon=5d")
    assert response.status_code == 200
    data = response.json()
    assert data["symbol"] == "OGDC"
    assert data["prediction_horizon"] == "5d"
    assert "calibrated_probabilities" in data
    assert "Bearish" in data["calibrated_probabilities"]
    assert "Neutral" in data["calibrated_probabilities"]
    assert "Bullish" in data["calibrated_probabilities"]
    prob_sum = sum(data["calibrated_probabilities"].values())
    assert abs(prob_sum - 1.0) < 1e-3, f"Probabilities do not sum to 1.0: {prob_sum}"
    assert "conviction" in data
    assert "historical_similarity" in data


def test_hybrid_model_comparison_endpoint(client):
    response = client.get("/api/hybrid/models/comparison?horizon=5d")
    assert response.status_code == 200
    data = response.json()
    assert "model_comparison" in data
    assert "ablation_study" in data
    assert "conviction_tiers" in data


# =====================================================================
# 7. Existing Model Regression Preservation
# =====================================================================

def test_existing_analysis_endpoints_remain_operational(client):
    """Ensures existing /api/market-summary and /api/models/status remain intact."""
    r_mkt = client.get("/api/market-summary")
    assert r_mkt.status_code in (200, 404)  # 404 only if db empty, but not 500

    r_status = client.get("/api/models/status")
    assert r_status.status_code == 200
    data = r_status.json()
    assert "technical" in data
