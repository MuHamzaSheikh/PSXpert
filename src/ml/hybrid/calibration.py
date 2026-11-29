"""
Probability Calibration and Reliability Metrics for PSX Multiclass Classifiers.

Supports:
- Platt Scaling (Sigmoid calibration via logistic regression)
- Isotonic Regression (One-vs-Rest isotonic calibration)
- Brier Score (Multiclass)
- Multi-class Log Loss
- Expected Calibration Error (ECE)
- Reliability Diagram binning
"""

import numpy as np
from typing import Dict, List, Tuple, Optional, Any
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import log_loss, brier_score_loss


def brier_score_multiclass(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """
    Computes standard multi-class Brier score:
    Brier = (1/N) * sum_i sum_k (p_ik - y_ik)^2
    """
    n_samples = len(y_true)
    n_classes = y_prob.shape[1]
    y_one_hot = np.zeros((n_samples, n_classes))
    for i, c in enumerate(y_true):
        y_one_hot[i, int(c)] = 1.0
    return float(np.mean(np.sum((y_prob - y_one_hot) ** 2, axis=1)))


def compute_expected_calibration_error(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 10
) -> Tuple[float, Dict[str, Any]]:
    """
    Computes Expected Calibration Error (ECE) and Maximum Calibration Error (MCE).
    ECE = sum_m (|B_m| / N) * |acc(B_m) - conf(B_m)|
    """
    confidences = np.max(y_prob, axis=1)
    predictions = np.argmax(y_prob, axis=1)
    accuracies = (predictions == y_true).astype(float)

    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    bin_lowers = bin_boundaries[:-1]
    bin_uppers = bin_boundaries[1:]

    ece = 0.0
    mce = 0.0
    bin_stats = []

    for bin_lower, bin_upper in zip(bin_lowers, bin_uppers):
        in_bin = (confidences > bin_lower) & (confidences <= bin_upper)
        prop_in_bin = np.mean(in_bin)

        if prop_in_bin > 0:
            accuracy_in_bin = np.mean(accuracies[in_bin])
            avg_confidence_in_bin = np.mean(confidences[in_bin])
            abs_diff = np.abs(avg_confidence_in_bin - accuracy_in_bin)
            ece += abs_diff * prop_in_bin
            mce = max(mce, abs_diff)
            bin_stats.append({
                "bin_range": (float(bin_lower), float(bin_upper)),
                "count": int(np.sum(in_bin)),
                "accuracy": float(accuracy_in_bin),
                "confidence": float(avg_confidence_in_bin),
                "diff": float(abs_diff)
            })

    return float(ece), {"ece": float(ece), "mce": float(mce), "bins": bin_stats}


class MulticlassProbabilityCalibrator:
    """
    Probability calibrator for multi-class classifiers.
    Ensures output probabilities are strictly normalized (sum to 1.0).
    """
    def __init__(self, method: str = "sigmoid"):
        """
        method: 'sigmoid' (Platt scaling) or 'isotonic'
        """
        self.method = method
        self.calibrators: List[Any] = []
        self.n_classes: int = 3
        self.is_fitted: bool = False

    def fit(self, y_prob: np.ndarray, y_true: np.ndarray):
        """
        Fits calibrators on validation probabilities and labels.
        """
        self.n_classes = y_prob.shape[1]
        self.calibrators = []

        for c in range(self.n_classes):
            y_binary = (y_true == c).astype(int)
            p_c = y_prob[:, c]

            if self.method == "sigmoid":
                # Logistic regression on raw probability
                # Using logit or raw probability
                eps = 1e-6
                p_c_clamped = np.clip(p_c, eps, 1.0 - eps)
                logit = np.log(p_c_clamped / (1.0 - p_c_clamped)).reshape(-1, 1)
                lr = LogisticRegression(C=1.0, solver="lbfgs")
                lr.fit(logit, y_binary)
                self.calibrators.append(lr)
            elif self.method == "isotonic":
                iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
                iso.fit(p_c, y_binary)
                self.calibrators.append(iso)
            else:
                raise ValueError(f"Unknown calibration method: {self.method}")

        self.is_fitted = True
        return self

    def predict_proba(self, y_prob: np.ndarray) -> np.ndarray:
        """
        Transforms raw probabilities to calibrated probabilities summing to 1.0.
        """
        if not self.is_fitted:
            return y_prob

        calibrated = np.zeros_like(y_prob)
        eps = 1e-6

        for c in range(self.n_classes):
            p_c = y_prob[:, c]
            if self.method == "sigmoid":
                p_c_clamped = np.clip(p_c, eps, 1.0 - eps)
                logit = np.log(p_c_clamped / (1.0 - p_c_clamped)).reshape(-1, 1)
                calibrated[:, c] = self.calibrators[c].predict_proba(logit)[:, 1]
            elif self.method == "isotonic":
                calibrated[:, c] = self.calibrators[c].predict(p_c)

        # Normalize to ensure valid probability simplex
        row_sums = calibrated.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        return calibrated / row_sums
