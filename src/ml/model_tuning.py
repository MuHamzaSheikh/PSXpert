"""
Time-Series-Aware Hyperparameter Optimization, Leaf Sweep & Identical-Condition
Model Comparison Suite (Issues #18, #19, #26, #29).
Compares HistGradientBoosting, LightGBM, and CatBoost on identical purged splits
using Macro-F1, Balanced Accuracy, MCC, per-class recall, Log-Loss, Brier, and ECE.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    log_loss,
    matthews_corrcoef,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.utils.class_weight import compute_sample_weight

try:
    import lightgbm as lgb
except ImportError:
    lgb = None

try:
    from catboost import CatBoostClassifier
except ImportError:
    CatBoostClassifier = None

try:
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
except ImportError:
    optuna = None

from src.sentiment.finbert_calibrator import compute_ece, compute_multiclass_brier

logger = logging.getLogger(__name__)

CLASS_NAMES = {0: "Bearish", 1: "Neutral", 2: "Bullish"}


def evaluate_comprehensive_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    probs: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """Computes full imbalanced-aware classification & calibration metrics (Issue #29)."""
    labels = [0, 1, 2]
    prec, rec, f1_per, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    out: Dict[str, Any] = {
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "mcc": round(float(matthews_corrcoef(y_true, y_pred)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "predicted_class_counts": {CLASS_NAMES[i]: int(np.sum(y_pred == i)) for i in labels},
        "distinct_classes_predicted": int(len(np.unique(y_pred))),
        "per_class_recall": {CLASS_NAMES[i]: round(float(rec[i]), 4) for i in labels},
        "per_class_precision": {CLASS_NAMES[i]: round(float(prec[i]), 4) for i in labels},
        "per_class_f1": {CLASS_NAMES[i]: round(float(f1_per[i]), 4) for i in labels},
        "per_class_support": {CLASS_NAMES[i]: int(sup[i]) for i in labels},
    }
    if probs is not None:
        clipped = np.clip(probs, 1e-7, 1.0 - 1e-7)
        clipped = clipped / np.sum(clipped, axis=1, keepdims=True)
        out["log_loss"] = round(float(log_loss(y_true, clipped, labels=labels)), 5)
        out["brier_score"] = compute_multiclass_brier(clipped, y_true, n_classes=3)
        out["ece"] = compute_ece(clipped, y_true, n_bins=10)
        try:
            out["macro_roc_auc"] = round(
                float(roc_auc_score(y_true, clipped, multi_class="ovr", average="macro")), 4
            )
        except ValueError:
            out["macro_roc_auc"] = None
    return out


def sweep_min_samples_leaf(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    leaf_values: Sequence[int] = (20, 50, 100, 200),
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Tests min_samples_leaf in {20, 50, 100, 200} on chronological validation (#18)
    to diagnose and eliminate underfitting from fixed min_samples_leaf=200.
    """
    sample_w = compute_sample_weight("balanced", y_train)
    results: List[Dict[str, Any]] = []

    for leaf in leaf_values:
        clf = HistGradientBoostingClassifier(
            max_iter=250,
            learning_rate=0.04,
            max_depth=6,
            min_samples_leaf=int(leaf),
            l2_regularization=1.0,
            early_stopping=True,
            n_iter_no_change=20,
            random_state=random_state,
        )
        clf.fit(X_train, y_train, sample_weight=sample_w)
        val_probs = clf.predict_proba(X_val)
        val_preds = np.argmax(val_probs, axis=1)
        m = evaluate_comprehensive_metrics(y_val, val_preds, val_probs)
        results.append({"min_samples_leaf": int(leaf), **m})

    best = max(results, key=lambda r: (r["macro_f1"], r["mcc"]))
    return {
        "best_min_samples_leaf": best["min_samples_leaf"],
        "best_val_macro_f1": best["macro_f1"],
        "sweep_results": results,
    }


def _fit_estimator(
    model_type: str,
    params: Dict[str, Any],
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    random_state: int = 42,
) -> Any:
    sw = compute_sample_weight("balanced", y_train) if params.get("balanced_weights", True) else None

    if model_type == "hist_gb":
        clf = HistGradientBoostingClassifier(
            max_iter=int(params.get("max_iter", 250)),
            learning_rate=float(params.get("learning_rate", 0.04)),
            max_depth=int(params.get("max_depth", 6)),
            min_samples_leaf=int(params.get("min_samples_leaf", 50)),
            l2_regularization=float(params.get("l2_regularization", 1.0)),
            early_stopping=True,
            n_iter_no_change=20,
            random_state=random_state,
        )
        clf.fit(X_train, y_train, sample_weight=sw)
        return clf

    if model_type == "lightgbm":
        if lgb is None:
            raise ImportError("lightgbm is not installed")
        clf = lgb.LGBMClassifier(
            objective="multiclass",
            num_class=3,
            n_estimators=int(params.get("n_estimators", 350)),
            learning_rate=float(params.get("learning_rate", 0.04)),
            num_leaves=int(params.get("num_leaves", 31)),
            min_child_samples=int(params.get("min_samples_leaf", 50)),
            reg_lambda=float(params.get("l2_regularization", 1.0)),
            subsample=float(params.get("subsample", 0.85)),
            colsample_bytree=float(params.get("colsample_bytree", 0.85)),
            class_weight="balanced" if params.get("balanced_weights", True) else None,
            random_state=random_state,
            n_jobs=-1,
            verbosity=-1,
        )
        clf.fit(
            X_train,
            y_train,
            eval_set=[(X_val, y_val)],
            callbacks=[lgb.early_stopping(25, verbose=False)],
        )
        return clf

    if model_type == "catboost":
        if CatBoostClassifier is None:
            raise ImportError("catboost is not installed")
        clf = CatBoostClassifier(
            loss_function="MultiClass",
            iterations=int(params.get("iterations", 400)),
            learning_rate=float(params.get("learning_rate", 0.05)),
            depth=int(params.get("max_depth", 6)),
            l2_leaf_reg=float(params.get("l2_regularization", 3.0)),
            min_data_in_leaf=int(params.get("min_samples_leaf", 50)),
            auto_class_weights="Balanced" if params.get("balanced_weights", True) else None,
            random_seed=random_state,
            verbose=False,
        )
        clf.fit(X_train, y_train, eval_set=(X_val, y_val), early_stopping_rounds=25, verbose=False)
        return clf

    raise ValueError(f"Unknown model_type: {model_type}")


def tune_model_chronological(
    model_type: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    n_trials: int = 10,
    random_state: int = 42,
) -> Tuple[Any, Dict[str, Any], Dict[str, Any]]:
    """
    Time-series-aware Optuna hyperparameter search strictly optimizing validation
    Macro-F1 (tie-broken by validation log-loss) without touching test data (#19).
    """
    if optuna is None or n_trials <= 1:
        default_params = {"min_samples_leaf": 50, "learning_rate": 0.04, "max_depth": 6, "l2_regularization": 1.0, "balanced_weights": True}
        est = _fit_estimator(model_type, default_params, X_train, y_train, X_val, y_val, random_state)
        probs = est.predict_proba(X_val)
        return est, default_params, evaluate_comprehensive_metrics(y_val, np.argmax(probs, axis=1), probs)

    best_bundle: Dict[str, Any] = {"score": -1.0, "model": None, "params": None, "val_metrics": None}

    def objective(trial: Any) -> float:
        params: Dict[str, Any] = {
            "learning_rate": trial.suggest_float("learning_rate", 0.015, 0.12, log=True),
            "min_samples_leaf": trial.suggest_categorical("min_samples_leaf", [20, 50, 100, 200]),
            "max_depth": trial.suggest_int("max_depth", 3, 8),
            "l2_regularization": trial.suggest_float("l2_regularization", 0.1, 10.0, log=True),
            "balanced_weights": trial.suggest_categorical("balanced_weights", [True, False]),
        }
        if model_type == "lightgbm":
            params["num_leaves"] = trial.suggest_int("num_leaves", 15, 63)
            params["colsample_bytree"] = trial.suggest_float("colsample_bytree", 0.6, 1.0)
            params["subsample"] = trial.suggest_float("subsample", 0.7, 1.0)

        est = _fit_estimator(model_type, params, X_train, y_train, X_val, y_val, random_state)
        probs = est.predict_proba(X_val)
        m = evaluate_comprehensive_metrics(y_val, np.argmax(probs, axis=1), probs)
        score = m["macro_f1"] + 0.15 * m["mcc"]
        if score > best_bundle["score"]:
            best_bundle["score"] = score
            best_bundle["model"] = est
            best_bundle["params"] = params
            best_bundle["val_metrics"] = m
        return score

    study = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=random_state),
    )
    study.optimize(objective, n_trials=n_trials)
    return best_bundle["model"], best_bundle["params"], best_bundle["val_metrics"]


def compare_gradient_boosters(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    n_trials: int = 8,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Compares HistGradientBoosting, LightGBM, and CatBoost under identical features,
    purged chronological splits, Optuna validation tuning, and untouched test evaluation (#26, #29).
    """
    candidates = ["hist_gb", "lightgbm", "catboost"]
    report: Dict[str, Any] = {}
    fitted_models: Dict[str, Any] = {}

    for mtype in candidates:
        try:
            est, best_params, val_m = tune_model_chronological(
                mtype, X_train, y_train, X_val, y_val, n_trials=n_trials, random_state=random_state
            )
            te_probs = est.predict_proba(X_test)
            te_preds = np.argmax(te_probs, axis=1)
            te_m = evaluate_comprehensive_metrics(y_test, te_preds, te_probs)
            report[mtype] = {
                "available": True,
                "best_params": best_params,
                "val_metrics": val_m,
                "test_metrics": te_m,
            }
            fitted_models[mtype] = est
        except ImportError as exc:
            report[mtype] = {"available": False, "reason": str(exc)}

    available_keys = [k for k, v in report.items() if v.get("available")]
    winner = (
        max(available_keys, key=lambda k: (report[k]["val_metrics"]["macro_f1"], report[k]["val_metrics"]["mcc"]))
        if available_keys
        else None
    )
    return {
        "selected_by_validation": winner,
        "models": report,
        "fitted_models": fitted_models,
    }
