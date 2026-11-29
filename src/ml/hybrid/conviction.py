"""
Empirical Conviction Gating and Volatility Barrier Module for Hybrid Architecture.

Features:
- Rigorous out-of-sample recalculation of conviction tier win rates, coverage, and net returns.
- Preserves compatibility with existing ConvictionTier and SelectiveAction enums.
- Dynamic ATR-based triple barriers (Take-Profit, Stop-Loss).
- Eliminates hardcoded historical assumptions in favor of empirical validation data.
"""

from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import pandas as pd
from src.ml.conviction_filter import (
    ConvictionTier,
    SelectiveAction,
    compute_dynamic_barriers
)


class EmpiricalConvictionEngine:
    """
    Evaluates and applies conviction gating with empirically measured tier statistics.
    """
    def __init__(
        self,
        threshold_ultra: float = 0.55,
        threshold_high: float = 0.50,
        threshold_mod: float = 0.42,
        trading_cost_bps: float = 50.0  # 50 bps round-trip transaction cost
    ):
        self.threshold_ultra = threshold_ultra
        self.threshold_high = threshold_high
        self.threshold_mod = threshold_mod
        self.friction = trading_cost_bps / 10000.0  # 0.0050

        # Empirical benchmarks initialized to default baselines, updated via fit()
        self.tier_benchmarks: Dict[str, Dict[str, Any]] = {
            ConvictionTier.ULTRA_HIGH_CONVICTION: {
                "min_confidence": threshold_ultra,
                "empirical_win_rate_pct": 0.0,
                "empirical_mean_net_return_pct": 0.0,
                "trade_coverage_pct": 0.0,
                "sample_size": 0,
                "selective_accuracy_pct": 0.0
            },
            ConvictionTier.HIGH_CONVICTION: {
                "min_confidence": threshold_high,
                "empirical_win_rate_pct": 0.0,
                "empirical_mean_net_return_pct": 0.0,
                "trade_coverage_pct": 0.0,
                "sample_size": 0,
                "selective_accuracy_pct": 0.0
            },
            ConvictionTier.MODERATE_CONVICTION: {
                "min_confidence": threshold_mod,
                "empirical_win_rate_pct": 0.0,
                "empirical_mean_net_return_pct": 0.0,
                "trade_coverage_pct": 0.0,
                "sample_size": 0,
                "selective_accuracy_pct": 0.0
            },
            ConvictionTier.LOW_CONVICTION_NOISE: {
                "min_confidence": 0.0,
                "empirical_win_rate_pct": 0.0,
                "empirical_mean_net_return_pct": 0.0,
                "trade_coverage_pct": 0.0,
                "sample_size": 0,
                "selective_accuracy_pct": 0.0
            }
        }
        self.is_calibrated = False

    def assign_tier(self, confidence: float) -> str:
        """Determines conviction tier from calibrated probability."""
        if confidence >= self.threshold_ultra:
            return ConvictionTier.ULTRA_HIGH_CONVICTION
        elif confidence >= self.threshold_high:
            return ConvictionTier.HIGH_CONVICTION
        elif confidence >= self.threshold_mod:
            return ConvictionTier.MODERATE_CONVICTION
        return ConvictionTier.LOW_CONVICTION_NOISE

    def evaluate_tier_performance(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        realized_returns: np.ndarray
    ) -> Dict[str, Dict[str, Any]]:
        """
        Computes empirical win rate, net return after friction, and selective accuracy
        for each conviction tier on a given dataset (validation or test).
        """
        confidences = np.max(y_prob, axis=1)
        preds = np.argmax(y_prob, axis=1)
        total_samples = len(y_true)

        results = {}
        tiers = [
            (ConvictionTier.ULTRA_HIGH_CONVICTION, self.threshold_ultra, 1.0),
            (ConvictionTier.HIGH_CONVICTION, self.threshold_high, self.threshold_ultra),
            (ConvictionTier.MODERATE_CONVICTION, self.threshold_mod, self.threshold_high),
            (ConvictionTier.LOW_CONVICTION_NOISE, 0.0, self.threshold_mod)
        ]

        for tier_name, lower_thresh, upper_thresh in tiers:
            if tier_name == ConvictionTier.ULTRA_HIGH_CONVICTION:
                mask = confidences >= lower_thresh
            else:
                mask = (confidences >= lower_thresh) & (confidences < upper_thresh)

            n_tier = int(np.sum(mask))
            coverage = (n_tier / total_samples) * 100.0 if total_samples > 0 else 0.0

            if n_tier > 0:
                tier_preds = preds[mask]
                tier_true = y_true[mask]
                tier_rets = realized_returns[mask]

                # Selective accuracy (exact 3-class match)
                sel_acc = float(np.mean(tier_preds == tier_true) * 100.0)

                # Directional trades: Bullish (2) or Bearish (0)
                dir_mask = (tier_preds == 2) | (tier_preds == 0)
                n_dir = int(np.sum(dir_mask))

                if n_dir > 0:
                    dir_preds = tier_preds[dir_mask]
                    dir_rets = tier_rets[dir_mask]

                    # Long return = ret - friction; Short return = -ret - friction
                    trade_rets = np.where(dir_preds == 2, dir_rets - self.friction, -dir_rets - self.friction)
                    win_count = np.sum(trade_rets > 0)
                    win_rate = float((win_count / n_dir) * 100.0)
                    mean_net_return = float(np.mean(trade_rets) * 100.0)
                else:
                    win_rate = 0.0
                    mean_net_return = 0.0
            else:
                sel_acc = 0.0
                win_rate = 0.0
                mean_net_return = 0.0

            results[tier_name] = {
                "min_confidence": lower_thresh,
                "empirical_win_rate_pct": round(win_rate, 2),
                "empirical_mean_net_return_pct": round(mean_net_return, 2),
                "trade_coverage_pct": round(coverage, 2),
                "sample_size": n_tier,
                "selective_accuracy_pct": round(sel_acc, 2)
            }

        return results

    def fit_empirical_benchmarks(
        self,
        val_y_true: np.ndarray,
        val_y_prob: np.ndarray,
        val_returns: np.ndarray
    ):
        """
        Fits empirical benchmarks strictly on validation period data.
        """
        self.tier_benchmarks = self.evaluate_tier_performance(val_y_true, val_y_prob, val_returns)
        self.is_calibrated = True
        return self

    def classify_prediction(
        self,
        probabilities: np.ndarray,
        current_price: Optional[float] = None,
        atr_pct: Optional[float] = None,
        horizon_sessions: int = 5
    ) -> Dict[str, Any]:
        """
        Classifies an individual prediction, assigns conviction tier,
        determines actionability, and calculates dynamic volatility barriers.
        """
        # probabilities shape (3,): [P(Bear), P(Neutral), P(Bull)]
        pred_idx = int(np.argmax(probabilities))
        condition_map = {0: "Bearish", 1: "Neutral", 2: "Bullish"}
        predicted_condition = condition_map[pred_idx]
        confidence = float(probabilities[pred_idx])

        tier = self.assign_tier(confidence)
        bench = self.tier_benchmarks.get(tier, {})

        is_directional = predicted_condition in ("Bullish", "Bearish")
        is_actionable = is_directional and (tier != ConvictionTier.LOW_CONVICTION_NOISE)

        if not is_actionable:
            selective_action = SelectiveAction.HOLD_CASH_NO_TRADE
            if not is_directional:
                guidance = f"Model predicts {predicted_condition} ({confidence:.1%}). Non-directional; hold cash."
            else:
                guidance = (
                    f"Low conviction ({predicted_condition} at {confidence:.1%}). "
                    f"Gated as noise (empirical win rate {bench.get('empirical_win_rate_pct', 0):.1f}%). Hold cash."
                )
        else:
            if predicted_condition == "Bullish":
                selective_action = SelectiveAction.ACTIONABLE_BULLISH
                guidance = (
                    f"Actionable Bullish ({tier}, confidence {confidence:.1%}). "
                    f"Empirical OOS win rate {bench.get('empirical_win_rate_pct', 0):.1f}%, "
                    f"net return {bench.get('empirical_mean_net_return_pct', 0):.2f}%."
                )
            else:
                selective_action = SelectiveAction.ACTIONABLE_BEARISH
                guidance = (
                    f"Actionable Bearish ({tier}, confidence {confidence:.1%}). "
                    f"Empirical OOS win rate {bench.get('empirical_win_rate_pct', 0):.1f}%, "
                    f"net return {bench.get('empirical_mean_net_return_pct', 0):.2f}%."
                )

        # Dynamic barriers calculation
        barriers = compute_dynamic_barriers(
            close_price=current_price,
            atr_pct=atr_pct,
            direction=predicted_condition,
            multiplier_tp=1.5,
            multiplier_sl=1.0,
            horizon_sessions=horizon_sessions
        )

        return {
            "tier": tier,
            "is_actionable": is_actionable,
            "selective_action": selective_action,
            "predicted_condition": predicted_condition,
            "confidence": round(confidence, 4),
            "empirical_win_rate_pct": bench.get("empirical_win_rate_pct", 0.0),
            "empirical_mean_net_return_pct": bench.get("empirical_mean_net_return_pct", 0.0),
            "trade_coverage_pct": bench.get("trade_coverage_pct", 0.0),
            "execution_guidance": guidance,
            "dynamic_barriers": barriers
        }
