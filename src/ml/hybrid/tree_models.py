"""
PSXpert / InvestOPak - Tree-Based Estimators Branch (Branch C).
Provides standalone estimators for Random Forest, LightGBM, XGBoost, and Decision Tree baseline.
Generates 3-class calibrated probabilities (Bearish=0, Neutral=1, Bullish=2) using structured
technical, fundamental, and market regime features.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from lightgbm import LGBMClassifier, early_stopping, log_evaluation
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

logger = logging.getLogger(__name__)


class TreeEstimatorSuite:
    """
    Manages and trains independent tree-based machine learning estimators
    using chronological training and validation splits.
    """

    def __init__(self, random_state: int = 42, n_jobs: int = -1):
        self.random_state = random_state
        self.n_jobs = n_jobs
        self.models: Dict[str, Any] = {}

    def build_decision_tree_baseline(self, max_depth: int = 4) -> DecisionTreeClassifier:
        """Simple interpretable baseline to establish non-ensemble performance floor."""
        return DecisionTreeClassifier(
            max_depth=max_depth,
            min_samples_leaf=100,
            class_weight="balanced",
            random_state=self.random_state,
        )

    def build_random_forest(
        self,
        n_estimators: int = 200,
        max_depth: int = 8,
        min_samples_leaf: int = 50,
    ) -> RandomForestClassifier:
        """Ensemble Random Forest with sub-sampling and balanced class weighting."""
        return RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            max_features="sqrt",
            class_weight="balanced_subsample",
            random_state=self.random_state,
            n_jobs=self.n_jobs,
        )

    def build_lightgbm(
        self,
        n_estimators: int = 500,
        learning_rate: float = 0.03,
        num_leaves: int = 31,
        max_depth: int = 6,
        min_child_samples: int = 100,
    ) -> LGBMClassifier:
        """Gradient Boosted Decision Trees via LightGBM with early stopping support."""
        return LGBMClassifier(
            objective="multiclass",
            num_class=3,
            n_estimators=n_estimators,
            learning_rate=learning_rate,
            num_leaves=num_leaves,
            max_depth=max_depth,
            min_child_samples=min_child_samples,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.7,
            reg_alpha=2.0,
            reg_lambda=10.0,
            random_state=self.random_state,
            n_jobs=self.n_jobs,
            verbose=-1,
        )

    def build_xgboost(
        self,
        n_estimators: int = 500,
        learning_rate: float = 0.03,
        max_depth: int = 5,
        min_child_weight: int = 100,
    ) -> XGBClassifier:
        """Extreme Gradient Boosting via XGBoost with multi:softprob objective."""
        return XGBClassifier(
            objective="multi:softprob",
            num_class=3,
            eval_metric="mlogloss",
            n_estimators=n_estimators,
            learning_rate=learning_rate,
            max_depth=max_depth,
            min_child_weight=min_child_weight,
            subsample=0.8,
            colsample_bytree=0.7,
            reg_alpha=2.0,
            reg_lambda=10.0,
            random_state=self.random_state,
            n_jobs=self.n_jobs,
        )

    def fit_all(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
        sample_weight: Optional[np.ndarray] = None,
        include_models: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Fits each requested tree model using strictly chronological training and validation.
        """
        targets = include_models or ["decision_tree", "random_forest", "lightgbm", "xgboost"]

        # 1. Decision Tree baseline
        if "decision_tree" in targets:
            dt = self.build_decision_tree_baseline()
            dt.fit(X_train, y_train, sample_weight=sample_weight)
            self.models["decision_tree"] = dt

        # 2. Random Forest
        if "random_forest" in targets:
            rf = self.build_random_forest()
            rf.fit(X_train, y_train, sample_weight=sample_weight)
            self.models["random_forest"] = rf

        # 3. LightGBM
        if "lightgbm" in targets:
            lgb = self.build_lightgbm()
            lgb.fit(
                X_train,
                y_train,
                sample_weight=sample_weight,
                eval_set=[(X_val, y_val)],
                callbacks=[early_stopping(stopping_rounds=30, verbose=False), log_evaluation(0)],
            )
            self.models["lightgbm"] = lgb

        # 4. XGBoost
        if "xgboost" in targets:
            xgb = self.build_xgboost()
            xgb.fit(
                X_train,
                y_train,
                sample_weight=sample_weight,
                eval_set=[(X_val, y_val)],
                verbose=False,
            )
            self.models["xgboost"] = xgb

        return self.models

    def predict_proba(self, model_name: str, X: np.ndarray) -> np.ndarray:
        """Returns [N, 3] probability distribution for the specified model."""
        if model_name not in self.models:
            raise KeyError(f"Model '{model_name}' has not been trained or registered.")
        return self.models[model_name].predict_proba(X)

    def predict_proba_all(self, X: np.ndarray) -> Dict[str, np.ndarray]:
        """Returns dictionary of model_name -> [N, 3] probability distribution."""
        results = {}
        for name, model in self.models.items():
            results[name] = model.predict_proba(X)
        return results
