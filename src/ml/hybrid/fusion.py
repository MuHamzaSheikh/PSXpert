"""
Hybrid Fusion and Stacking Layer for InvestOPak / PSXpert.

Implements leakage-safe out-of-fold (OOF) stacking combining:
- Tree-based probabilities (Random Forest, LightGBM, XGBoost)
- Transformer temporal probabilities and embeddings
- Historical similarity statistics
- HMM regime indicators
- Fundamental financial ratios
- News sentiment representations

Supports:
- Regularized Logistic Regression baseline fusion (L2, multinomial)
- Flexible Gradient-Boosted meta-classifier (LightGBM)
- Chronological expanding-window cross-validation with purging and embargo
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
import lightgbm as lgb
import logging

logger = logging.getLogger(__name__)


class PurgedExpandingWindowSplitter:
    """
    Chronological expanding window splitter with purging and embargo
    to prevent target overlap leakage in time-series stacking.
    """
    def __init__(self, n_splits: int = 3, horizon: int = 20, min_train_ratio: float = 0.4):
        self.n_splits = n_splits
        self.horizon = horizon
        self.min_train_ratio = min_train_ratio

    def split(self, n_samples: int):
        """
        Yields (train_indices, val_indices) for each fold.
        Ensures a gap of `horizon` between train end and val start if labels look ahead.
        """
        min_train_size = int(n_samples * self.min_train_ratio)
        remaining = n_samples - min_train_size
        fold_size = remaining // self.n_splits

        for i in range(self.n_splits):
            val_start = min_train_size + i * fold_size
            val_end = min_train_size + (i + 1) * fold_size if i < self.n_splits - 1 else n_samples
            
            # Purge: train ends `horizon` steps before val_start
            train_end = max(0, val_start - self.horizon)
            train_idx = np.arange(0, train_end)
            val_idx = np.arange(val_start, val_end)

            if len(train_idx) > 50 and len(val_idx) > 10:
                yield train_idx, val_idx


class HybridFusionMetaModel:
    """
    Trainable fusion layer combining base model outputs and multimodal representations.
    """
    def __init__(
        self,
        meta_learner_type: str = "logistic_regression",
        c_reg: float = 1.0,
        random_state: int = 42
    ):
        self.meta_learner_type = meta_learner_type
        self.c_reg = c_reg
        self.random_state = random_state
        self.scaler = StandardScaler()
        self.model = None
        self.feature_names: List[str] = []
        self.is_fitted = False

    def build_meta_features(
        self,
        tree_probs: Dict[str, np.ndarray],
        transformer_probs: Optional[np.ndarray] = None,
        transformer_embeddings: Optional[np.ndarray] = None,
        similarity_stats: Optional[np.ndarray] = None,
        regime_features: Optional[np.ndarray] = None,
        fundamental_features: Optional[np.ndarray] = None,
        news_features: Optional[np.ndarray] = None
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Concatenates diverse prediction signals into a structured meta-feature matrix.
        """
        parts = []
        names = []

        # 1. Tree probabilities (RF, LightGBM, XGBoost)
        for model_name in sorted(tree_probs.keys()):
            probs = tree_probs[model_name]
            if probs is not None and len(probs) > 0:
                parts.append(probs)
                names.extend([f"{model_name}_prob_bear", f"{model_name}_prob_neut", f"{model_name}_prob_bull"])

        # 2. Transformer probabilities
        if transformer_probs is not None and len(transformer_probs) > 0:
            parts.append(transformer_probs)
            names.extend(["trans_prob_bear", "trans_prob_neut", "trans_prob_bull"])

        # 3. Historical similarity stats (e.g. 5 features: frac_bear, frac_neut, frac_bull, mean_sim, max_sim)
        if similarity_stats is not None and len(similarity_stats) > 0:
            parts.append(similarity_stats)
            dim_sim = similarity_stats.shape[1]
            names.extend([f"sim_stat_{i}" for i in range(dim_sim)])

        # 4. HMM regime features
        if regime_features is not None and len(regime_features) > 0:
            parts.append(regime_features)
            dim_reg = regime_features.shape[1]
            names.extend([f"regime_feat_{i}" for i in range(dim_reg)])

        # 5. Fundamental features
        if fundamental_features is not None and len(fundamental_features) > 0:
            parts.append(fundamental_features)
            dim_fund = fundamental_features.shape[1]
            names.extend([f"fund_feat_{i}" for i in range(dim_fund)])

        # 6. News features
        if news_features is not None and len(news_features) > 0:
            parts.append(news_features)
            dim_news = news_features.shape[1]
            names.extend([f"news_feat_{i}" for i in range(dim_news)])

        # 7. Compressed transformer embeddings (e.g. first 8-16 dims to avoid overparameterization)
        if transformer_embeddings is not None and len(transformer_embeddings) > 0:
            emb_sub = transformer_embeddings[:, :min(16, transformer_embeddings.shape[1])]
            parts.append(emb_sub)
            names.extend([f"trans_emb_{i}" for i in range(emb_sub.shape[1])])

        if not parts:
            raise ValueError("No input signals provided to build meta features.")

        X_meta = np.hstack(parts)
        # Handle any residual NaNs or Infs
        X_meta = np.nan_to_num(X_meta, nan=0.0, posinf=1.0, neginf=-1.0)
        return X_meta, names

    def fit(self, X_meta: np.ndarray, y: np.ndarray, feature_names: Optional[List[str]] = None):
        """
        Fits the fusion meta-learner.
        """
        if feature_names:
            self.feature_names = feature_names

        X_scaled = self.scaler.fit_transform(X_meta)

        if self.meta_learner_type == "logistic_regression":
            self.model = LogisticRegression(
                C=self.c_reg,
                penalty="l2",
                multi_class="multinomial",
                solver="lbfgs",
                max_iter=1000,
                random_state=self.random_state
            )
        elif self.meta_learner_type == "gradient_boosting":
            self.model = lgb.LGBMClassifier(
                n_estimators=50,
                learning_rate=0.05,
                max_depth=3,
                num_leaves=7,
                subsample=0.8,
                random_state=self.random_state,
                verbose=-1
            )
        else:
            raise ValueError(f"Unknown meta_learner_type: {self.meta_learner_type}")

        self.model.fit(X_scaled, y)
        self.is_fitted = True
        return self

    def predict_proba(self, X_meta: np.ndarray) -> np.ndarray:
        """
        Generates calibrated class probabilities [P(Bear), P(Neutral), P(Bull)].
        """
        if not self.is_fitted:
            raise RuntimeError("HybridFusionMetaModel must be fitted before predict_proba.")

        X_scaled = self.scaler.transform(X_meta)
        probs = self.model.predict_proba(X_scaled)
        
        # Ensure 3-class shape (in case some class was missing during fit)
        if probs.shape[1] < 3:
            full_probs = np.zeros((len(probs), 3))
            classes = self.model.classes_
            for idx, c in enumerate(classes):
                full_probs[:, int(c)] = probs[:, idx]
            probs = full_probs

        # Ensure valid probability distribution summing to 1.0
        row_sums = probs.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        return probs / row_sums

    def predict(self, X_meta: np.ndarray) -> np.ndarray:
        probs = self.predict_proba(X_meta)
        return np.argmax(probs, axis=1)

    def get_feature_importances(self) -> Dict[str, float]:
        """
        Returns feature importance or magnitude of coefficients.
        """
        if not self.is_fitted:
            return {}
        if self.meta_learner_type == "logistic_regression":
            coefs = np.mean(np.abs(self.model.coef_), axis=0)
            return {name: float(coefs[i]) for i, name in enumerate(self.feature_names) if i < len(coefs)}
        elif self.meta_learner_type == "gradient_boosting":
            imps = self.model.feature_importances_
            return {name: float(imps[i]) for i, name in enumerate(self.feature_names) if i < len(imps)}
        return {}
