"""
Event-Grouped & Chronological Holdout Probability Calibrator (Issue #16).
Eliminates duplicate-event leakage during FinBERT/classifier calibration by using
GroupKFold on `event_group_id` plus a chronological holdout check for temperature scaling.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import minimize
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold


def _softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    scaled = logits / max(0.05, float(temperature))
    shifted = scaled - np.max(scaled, axis=1, keepdims=True)
    exp_x = np.exp(shifted)
    return exp_x / np.sum(exp_x, axis=1, keepdims=True)


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10) -> float:
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == y_true).astype(np.float64)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (confidences > bins[i]) & (confidences <= bins[i + 1]) if i > 0 else (confidences >= bins[i]) & (confidences <= bins[i + 1])
        if np.any(mask):
            ece += (np.sum(mask) / len(y_true)) * abs(float(np.mean(accuracies[mask])) - float(np.mean(confidences[mask])))
    return round(float(ece), 5)


def compute_multiclass_brier(probs: np.ndarray, y_true: np.ndarray, n_classes: int = 3) -> float:
    one_hot = np.eye(n_classes)[y_true]
    return round(float(np.mean(np.sum((probs - one_hot) ** 2, axis=1))), 5)


def _fit_temperature_on_logits(logits: np.ndarray, y_true: np.ndarray) -> float:
    def obj(t_arr: np.ndarray) -> float:
        probs = np.clip(_softmax(logits, float(t_arr[0])), 1e-7, 1.0 - 1e-7)
        return float(log_loss(y_true, probs, labels=list(range(logits.shape[1]))))

    res = minimize(obj, x0=np.array([1.0]), bounds=[(0.1, 10.0)], method="L-BFGS-B")
    return round(float(res.x[0]), 4)


def fit_event_grouped_calibrator(
    val_logits: np.ndarray,
    val_labels: np.ndarray,
    event_groups: List[str],
    n_splits: int = 5,
) -> Dict[str, Any]:
    """
    Fits temperature scaling using GroupKFold on `event_group_id` so articles covering
    the same news event NEVER split across calibration fit & eval folds (#16).
    Also evaluates a chronological 70/30 holdout inside validation.
    """
    groups = np.asarray(event_groups)
    unique_groups = np.unique(groups)
    eff_splits = min(n_splits, len(unique_groups))

    oof_probs = np.zeros_like(val_logits, dtype=np.float64)
    fold_temps: List[float] = []

    if eff_splits >= 2:
        gkf = GroupKFold(n_splits=eff_splits)
        for tr_idx, ev_idx in gkf.split(val_logits, val_labels, groups):
            # Strict zero-overlap assertion
            assert set(groups[tr_idx]).isdisjoint(set(groups[ev_idx]))
            t_fold = _fit_temperature_on_logits(val_logits[tr_idx], val_labels[tr_idx])
            fold_temps.append(t_fold)
            oof_probs[ev_idx] = _softmax(val_logits[ev_idx], t_fold)
        final_temp = round(float(np.median(fold_temps)), 4)
    else:
        final_temp = _fit_temperature_on_logits(val_logits, val_labels)
        oof_probs = _softmax(val_logits, final_temp)

    # Chronological holdout check (first 70% fit -> last 30% evaluate, grouped)
    cut = max(1, int(len(val_logits) * 0.70))
    holdout_fit_groups = set(groups[:cut])
    ho_tr_mask = np.array([g in holdout_fit_groups for g in groups])
    ho_ev_mask = ~ho_tr_mask
    chrono_report: Dict[str, Any] = {"available": False}
    if np.sum(ho_tr_mask) >= 5 and np.sum(ho_ev_mask) >= 3:
        t_chrono = _fit_temperature_on_logits(val_logits[ho_tr_mask], val_labels[ho_tr_mask])
        raw_ho = _softmax(val_logits[ho_ev_mask], 1.0)
        cal_ho = _softmax(val_logits[ho_ev_mask], t_chrono)
        chrono_report = {
            "available": True,
            "temperature": t_chrono,
            "raw_log_loss": round(float(log_loss(val_labels[ho_ev_mask], raw_ho, labels=[0, 1, 2])), 5),
            "cal_log_loss": round(float(log_loss(val_labels[ho_ev_mask], cal_ho, labels=[0, 1, 2])), 5),
            "raw_ece": compute_ece(raw_ho, val_labels[ho_ev_mask]),
            "cal_ece": compute_ece(cal_ho, val_labels[ho_ev_mask]),
        }

    raw_probs = _softmax(val_logits, 1.0)
    raw_ll = round(float(log_loss(val_labels, raw_probs, labels=[0, 1, 2])), 5)
    cal_ll = round(float(log_loss(val_labels, oof_probs, labels=[0, 1, 2])), 5)
    keep_calibration = cal_ll < raw_ll

    return {
        "selected_temperature": final_temp if keep_calibration else 1.0,
        "calibration_improved_oof_logloss": keep_calibration,
        "fold_temperatures": fold_temps,
        "oof_raw_log_loss": raw_ll,
        "oof_cal_log_loss": cal_ll,
        "oof_raw_ece": compute_ece(raw_probs, val_labels),
        "oof_cal_ece": compute_ece(oof_probs, val_labels),
        "oof_raw_brier": compute_multiclass_brier(raw_probs, val_labels),
        "oof_cal_brier": compute_multiclass_brier(oof_probs, val_labels),
        "chronological_holdout": chrono_report,
    }
