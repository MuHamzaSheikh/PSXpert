"""
PSXpert / InvestOPak - Fundamental and News Learning Branch (Branch B).
Encodes point-in-time financial statement ratios and causal news/announcement sentiment representations.
Strictly respects point-in-time publication dates (<= t) with explicit missing-modality indicators.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

# Core Point-In-Time Fundamental Feature List
CORE_FUNDAMENTAL_COLS = [
    "eps_pkr",
    "pe_pit",
    "pb_pit",
    "roe",
    "roa",
    "revenue_growth_yoy",
    "net_income_growth_yoy",
    "net_margin",
    "operating_margin",
    "debt_to_equity",
    "current_ratio",
    "interest_coverage",
    "fcf_yield_pit",
]

# Core Causal News & Announcement Features
CORE_NEWS_COLS = [
    "news_count_30d",
    "announcement_count_30d",
    "mean_sentiment_30d",
    "positive_sentiment_ratio_30d",
    "negative_sentiment_ratio_30d",
    "sentiment_momentum_7d_vs_30d",
]


class PointInTimeFundamentalEncoder(BaseEstimator, TransformerMixin):
    """
    Encodes point-in-time fundamental statement ratios.
    Never fabricates missing financial statements or future disclosures.
    Uses explicit missingness indicator flags alongside train-fitted median imputation.
    """

    def __init__(self, feature_cols: Optional[List[str]] = None):
        self.feature_cols = feature_cols or list(CORE_FUNDAMENTAL_COLS)
        self.scaler = StandardScaler()
        self.medians_: Dict[str, float] = {}
        self.is_fitted: bool = False

    def fit(self, X: pd.DataFrame, y: Any = None) -> "PointInTimeFundamentalEncoder":
        """Computes feature medians strictly on eligible training split observations."""
        self.medians_ = {}
        imputed_cols = []
        for col in self.feature_cols:
            if col in X.columns:
                series = pd.to_numeric(X[col], errors="coerce")
                val_med = float(series.median()) if not series.dropna().empty else 0.0
                self.medians_[col] = 0.0 if np.isnan(val_med) else val_med
                imputed_cols.append(col)
            else:
                self.medians_[col] = 0.0

        # Fit standard scaler on train-imputed values
        imputed_vals = np.zeros((len(X), len(self.feature_cols)), dtype=np.float32)
        for i, col in enumerate(self.feature_cols):
            if col in X.columns:
                vals = pd.to_numeric(X[col], errors="coerce").fillna(self.medians_[col]).to_numpy()
            else:
                vals = np.full(len(X), self.medians_[col])
            imputed_vals[:, i] = vals

        self.scaler.fit(imputed_vals)
        self.is_fitted = True
        return self

    def transform(self, X: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        Transforms input frame into:
        1. Scaled fundamental features: [N, num_fundamental_features]
        2. Missingness indicator flags: [N, num_fundamental_features + 1] (including overall has_fundamentals)
        3. Feature names list
        """
        n_samples = len(X)
        imputed_vals = np.zeros((n_samples, len(self.feature_cols)), dtype=np.float32)
        missing_indicators = np.zeros((n_samples, len(self.feature_cols) + 1), dtype=np.float32)

        has_any_fundamental = np.zeros(n_samples, dtype=bool)

        for i, col in enumerate(self.feature_cols):
            if col in X.columns:
                series = pd.to_numeric(X[col], errors="coerce")
                is_missing = series.isna().to_numpy()
                missing_indicators[:, i] = is_missing.astype(np.float32)
                has_any_fundamental |= (~is_missing)
                fill_val = self.medians_.get(col, 0.0)
                imputed_vals[:, i] = series.fillna(fill_val).to_numpy()
            else:
                missing_indicators[:, i] = 1.0
                imputed_vals[:, i] = self.medians_.get(col, 0.0)

        # Overall indicator: 1.0 if at least one audited fundamental metric exists, else 0.0
        missing_indicators[:, -1] = has_any_fundamental.astype(np.float32)

        scaled_vals = self.scaler.transform(imputed_vals)

        feature_names = [f"fund_{c}" for c in self.feature_cols]
        indicator_names = [f"fund_missing_{c}" for c in self.feature_cols] + ["has_fundamental_data"]

        combined_features = np.hstack([scaled_vals, missing_indicators])
        all_names = feature_names + indicator_names
        return combined_features, missing_indicators, all_names


class PointInTimeNewsEncoder:
    """
    Extracts causal, point-in-time news and announcement sentiment features.
    Documents dated > t are strictly prohibited.
    Preserves genuine document sparsity (no fabricated news or sentiments).
    """

    def __init__(self, lookback_days: int = 30):
        self.lookback_days = lookback_days

    def extract_features_from_records(
        self,
        news_records: List[Dict[str, Any]],
        announcement_records: List[Dict[str, Any]],
        as_of_date: date | str,
    ) -> Dict[str, float]:
        """
        Aggregates news and corporate announcements strictly published on or before as_of_date.
        """
        cutoff_date = (
            datetime.strptime(as_of_date, "%Y-%m-%d").date()
            if isinstance(as_of_date, str)
            else as_of_date
        )

        valid_news = []
        for n in news_records:
            pub_raw = n.get("published_at") or n.get("posting_date")
            if pub_raw:
                pub_d = (
                    datetime.strptime(str(pub_raw)[:10], "%Y-%m-%d").date()
                    if isinstance(pub_raw, str)
                    else pub_raw
                )
                delta_days = (cutoff_date - pub_d).days
                if 0 <= delta_days <= self.lookback_days:
                    valid_news.append((delta_days, n))

        valid_ann = []
        for a in announcement_records:
            post_raw = a.get("posting_date")
            if post_raw:
                post_d = (
                    datetime.strptime(str(post_raw)[:10], "%Y-%m-%d").date()
                    if isinstance(post_raw, str)
                    else post_raw
                )
                delta_days = (cutoff_date - post_d).days
                if 0 <= delta_days <= self.lookback_days:
                    valid_ann.append((delta_days, a))

        news_count = len(valid_news)
        ann_count = len(valid_ann)
        has_news = float(news_count > 0 or ann_count > 0)

        if news_count == 0:
            return {
                "news_count_30d": 0.0,
                "announcement_count_30d": float(ann_count),
                "mean_sentiment_30d": 0.0,
                "positive_sentiment_ratio_30d": 0.0,
                "negative_sentiment_ratio_30d": 0.0,
                "sentiment_momentum_7d_vs_30d": 0.0,
                "has_news_data": has_news,
            }

        scores_30d = []
        scores_7d = []
        pos_count = 0
        neg_count = 0

        for delta_days, item in valid_news:
            score = float(item.get("sentiment_score", 0.0))
            scores_30d.append(score)
            if delta_days <= 7:
                scores_7d.append(score)
            if score > 0.15:
                pos_count += 1
            elif score < -0.15:
                neg_count += 1

        mean_30d = float(np.mean(scores_30d)) if scores_30d else 0.0
        mean_7d = float(np.mean(scores_7d)) if scores_7d else mean_30d
        momentum = mean_7d - mean_30d

        return {
            "news_count_30d": float(news_count),
            "announcement_count_30d": float(ann_count),
            "mean_sentiment_30d": mean_30d,
            "positive_sentiment_ratio_30d": pos_count / max(1, news_count),
            "negative_sentiment_ratio_30d": neg_count / max(1, news_count),
            "sentiment_momentum_7d_vs_30d": momentum,
            "has_news_data": 1.0,
        }

    def build_causal_news_feature_matrix(
        self,
        df: pd.DataFrame,
        news_df: Optional[pd.DataFrame] = None,
        ann_df: Optional[pd.DataFrame] = None,
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Builds causal news feature matrix for a panel dataframe containing ['symbol', 'trading_date'].
        If news_df is empty or None, returns zeroed features with has_news_data=0.0.
        """
        feature_names = list(CORE_NEWS_COLS) + ["has_news_data"]
        n_samples = len(df)
        matrix = np.zeros((n_samples, len(feature_names)), dtype=np.float32)

        if news_df is None or news_df.empty:
            return matrix, feature_names

        # Fast lookup indexing
        news_by_sym = {s: grp.to_dict("records") for s, grp in news_df.groupby("symbol")}
        ann_by_sym = (
            {s: grp.to_dict("records") for s, grp in ann_df.groupby("symbol")}
            if ann_df is not None and not ann_df.empty
            else {}
        )

        for i, row in enumerate(df.itertuples(index=False)):
            sym = getattr(row, "symbol", "")
            t_date = getattr(row, "trading_date", None)
            if not sym or not t_date:
                continue

            sym_news = news_by_sym.get(sym, [])
            sym_ann = ann_by_sym.get(sym, [])
            feats = self.extract_features_from_records(sym_news, sym_ann, t_date)
            for j, fn in enumerate(feature_names):
                matrix[i, j] = feats.get(fn, 0.0)

        return matrix, feature_names
