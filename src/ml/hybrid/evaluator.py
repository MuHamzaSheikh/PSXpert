"""
Comprehensive Multi-Metric Evaluator for Hybrid PSX Stock Models.

Calculates:
- Classification metrics: Accuracy, Balanced Accuracy, Macro F1, Precision/Recall per class, Confusion Matrix
- Probability calibration metrics: Multiclass Brier Score, Multi-class Log Loss, Expected Calibration Error (ECE)
- Selective conviction metrics: Coverage, Selective Accuracy, Directional Win Rate
- Realistic trading simulation metrics: Net Return after 50 bps friction, Annualized Sharpe, Max Drawdown, Trade Count
- Breakdown diagnostics: By horizon (5d, 10d, 20d), by HMM market regime, by stock
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    confusion_matrix,
    log_loss
)
from src.ml.hybrid.calibration import (
    brier_score_multiclass,
    compute_expected_calibration_error
)


def compute_trading_performance(
    y_pred: np.ndarray,
    realized_returns: np.ndarray,
    friction: float = 0.0050
) -> Dict[str, Any]:
    """
    Computes realistic non-overlapping trading performance:
    - Long on Bullish (2): return = ret - friction
    - Short on Bearish (0): return = -ret - friction (or 0 if long-only cash)
    - Cash on Neutral (1): return = 0.0
    """
    n_samples = len(y_pred)
    if n_samples == 0:
        return {"net_return_pct": 0.0, "win_rate_pct": 0.0, "trades": 0, "sharpe": 0.0, "max_drawdown_pct": 0.0}

    # Actionable mask: Bullish (2) or Bearish (0)
    actionable_mask = (y_pred == 2) | (y_pred == 0)
    n_trades = int(np.sum(actionable_mask))

    trade_returns = np.zeros(n_samples)
    trade_returns[y_pred == 2] = realized_returns[y_pred == 2] - friction
    trade_returns[y_pred == 0] = -realized_returns[y_pred == 0] - friction

    if n_trades > 0:
        dir_returns = trade_returns[actionable_mask]
        win_count = np.sum(dir_returns > 0)
        win_rate = (win_count / n_trades) * 100.0
        mean_ret = float(np.mean(dir_returns) * 100.0)
        cum_ret = float(np.prod(1.0 + dir_returns) - 1.0) * 100.0

        # Annualized Sharpe (assuming ~250 trading days / horizon sessions)
        std_ret = np.std(dir_returns)
        sharpe = float((np.mean(dir_returns) / (std_ret + 1e-8)) * np.sqrt(250 / 5.0)) if std_ret > 0 else 0.0

        # Maximum Drawdown on cumulative equity curve
        equity_curve = np.cumprod(1.0 + trade_returns)
        peak = np.maximum.accumulate(equity_curve)
        drawdowns = (equity_curve - peak) / peak
        max_dd = float(np.min(drawdowns) * 100.0)
    else:
        win_rate = 0.0
        mean_ret = 0.0
        cum_ret = 0.0
        sharpe = 0.0
        max_dd = 0.0

    return {
        "trades": n_trades,
        "trade_coverage_pct": round((n_trades / n_samples) * 100.0, 2),
        "directional_win_rate_pct": round(win_rate, 2),
        "mean_trade_net_return_pct": round(mean_ret, 3),
        "cumulative_net_return_pct": round(cum_ret, 2),
        "annualized_sharpe": round(sharpe, 2),
        "max_drawdown_pct": round(max_dd, 2)
    }


def evaluate_model_predictions(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    realized_returns: Optional[np.ndarray] = None,
    friction: float = 0.0050,
    model_name: str = "Model"
) -> Dict[str, Any]:
    """
    Evaluates complete predictive and trading profile for a single model on a dataset.
    """
    y_pred = np.argmax(y_prob, axis=1)
    acc = float(accuracy_score(y_true, y_pred) * 100.0)
    bal_acc = float(balanced_accuracy_score(y_true, y_pred) * 100.0)
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0) * 100.0)

    # Class-wise precision, recall, f1
    p_per_class = precision_score(y_true, y_pred, average=None, zero_division=0)
    r_per_class = recall_score(y_true, y_pred, average=None, zero_division=0)
    f1_per_class = f1_score(y_true, y_pred, average=None, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).tolist()

    # Probability calibration metrics
    brier = brier_score_multiclass(y_true, y_prob)
    # Clip prob for log loss
    eps = 1e-6
    clamped_prob = np.clip(y_prob, eps, 1.0 - eps)
    clamped_prob = clamped_prob / clamped_prob.sum(axis=1, keepdims=True)
    try:
        ll = float(log_loss(y_true, clamped_prob, labels=[0, 1, 2]))
    except Exception:
        ll = 999.0

    ece, ece_diag = compute_expected_calibration_error(y_true, y_prob, n_bins=10)

    # Selective / conviction stats
    actionable_mask = (y_pred == 2) | (y_pred == 0)
    sel_acc = float(np.mean(y_pred[actionable_mask] == y_true[actionable_mask]) * 100.0) if np.sum(actionable_mask) > 0 else 0.0

    # Trading metrics if realized returns provided
    if realized_returns is not None:
        trading_stats = compute_trading_performance(y_pred, realized_returns, friction)
    else:
        trading_stats = {}

    return {
        "model_name": model_name,
        "sample_count": len(y_true),
        "accuracy_pct": round(acc, 2),
        "balanced_accuracy_pct": round(bal_acc, 2),
        "macro_f1_pct": round(macro_f1, 2),
        "precision_by_class": {
            "Bearish": round(float(p_per_class[0]) * 100.0, 2) if len(p_per_class) > 0 else 0.0,
            "Neutral": round(float(p_per_class[1]) * 100.0, 2) if len(p_per_class) > 1 else 0.0,
            "Bullish": round(float(p_per_class[2]) * 100.0, 2) if len(p_per_class) > 2 else 0.0,
        },
        "recall_by_class": {
            "Bearish": round(float(r_per_class[0]) * 100.0, 2) if len(r_per_class) > 0 else 0.0,
            "Neutral": round(float(r_per_class[1]) * 100.0, 2) if len(r_per_class) > 1 else 0.0,
            "Bullish": round(float(r_per_class[2]) * 100.0, 2) if len(r_per_class) > 2 else 0.0,
        },
        "f1_by_class": {
            "Bearish": round(float(f1_per_class[0]) * 100.0, 2) if len(f1_per_class) > 0 else 0.0,
            "Neutral": round(float(f1_per_class[1]) * 100.0, 2) if len(f1_per_class) > 1 else 0.0,
            "Bullish": round(float(f1_per_class[2]) * 100.0, 2) if len(f1_per_class) > 2 else 0.0,
        },
        "confusion_matrix": cm,
        "brier_score": round(brier, 4),
        "log_loss": round(ll, 4),
        "ece": round(ece, 4),
        "ece_diagnostics": ece_diag,
        "selective_accuracy_pct": round(sel_acc, 2),
        **trading_stats
    }


def evaluate_breakdowns(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    regimes: Optional[np.ndarray] = None,
    symbols: Optional[np.ndarray] = None,
    regime_names: Optional[Dict[int, str]] = None
) -> Dict[str, Any]:
    """
    Computes accuracy breakdowns by market regime and by stock symbol.
    """
    y_pred = np.argmax(y_prob, axis=1)
    breakdowns = {}

    # By regime
    if regimes is not None:
        regime_acc = {}
        for r_id in np.unique(regimes):
            mask = regimes == r_id
            name = regime_names.get(int(r_id), f"Regime_{r_id}") if regime_names else f"Regime_{r_id}"
            if np.sum(mask) > 10:
                acc = float(np.mean(y_pred[mask] == y_true[mask]) * 100.0)
                regime_acc[name] = {"accuracy_pct": round(acc, 2), "sample_count": int(np.sum(mask))}
        breakdowns["by_regime"] = regime_acc

    # By symbol (top 15)
    if symbols is not None:
        symbol_acc = {}
        for sym in np.unique(symbols):
            mask = symbols == sym
            if np.sum(mask) >= 50:
                acc = float(np.mean(y_pred[mask] == y_true[mask]) * 100.0)
                symbol_acc[sym] = {"accuracy_pct": round(acc, 2), "sample_count": int(np.sum(mask))}
        breakdowns["by_symbol"] = symbol_acc

    return breakdowns
