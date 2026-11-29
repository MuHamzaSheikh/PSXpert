"""
PSXpert / InvestOPak - Historical Market Similarity Retrieval Module.
Implements embedding-based and structured-feature historical situation retrieval.
Strictly point-in-time eligible: neighbor's forward outcome must have completely ended
before the query prediction timestamp (target_end_date < t_query), strictly preventing future leakage.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class HistoricalSimilarityRetriever:
    """
    Embedding-based and feature-based historical market similarity engine.
    Retrieves top-K historically similar market contexts and calculates their actual subsequent outcomes.
    """

    def __init__(
        self,
        similarity_metric: str = "cosine",  # 'cosine' or 'euclidean_standardized'
        metric: Optional[str] = None,
        k_neighbors: int = 10,
    ):
        self.similarity_metric = metric or similarity_metric
        self.k_neighbors = k_neighbors

        self.historical_embeddings: Optional[np.ndarray] = None
        self.historical_dates: Optional[np.ndarray] = None
        self.historical_end_dates: Optional[np.ndarray] = None
        self.historical_symbols: Optional[np.ndarray] = None
        self.historical_returns: Optional[np.ndarray] = None
        self.historical_labels: Optional[np.ndarray] = None
        self.is_indexed: bool = False

    def fit(
        self,
        embeddings: np.ndarray,
        labels: np.ndarray,
        dates: np.ndarray,
        horizon_sessions: int = 5,
        symbols: Optional[np.ndarray] = None,
        returns: Optional[np.ndarray] = None,
    ) -> "HistoricalSimilarityRetriever":
        """Convenience method for building index with date alignment."""
        n_samples = len(embeddings)
        syms = symbols if symbols is not None else np.array(["PSX"] * n_samples)
        rets = returns if returns is not None else np.zeros(n_samples, dtype=np.float32)
        
        # Approximate target end dates by offset (or ISO strings)
        date_strs = [str(d) for d in dates]
        end_dates = []
        for d in date_strs:
            try:
                dt = pd.to_datetime(d) + pd.Timedelta(days=int(horizon_sessions * 1.5))
                end_dates.append(dt.strftime("%Y-%m-%d"))
            except Exception:
                end_dates.append(d)

        return self.build_index(
            embeddings=embeddings,
            trading_dates=np.array(date_strs),
            target_end_dates=np.array(end_dates),
            symbols=syms,
            forward_returns=rets,
            forward_labels=labels
        )

    def build_index(
        self,
        embeddings: np.ndarray,
        trading_dates: np.ndarray,
        target_end_dates: np.ndarray,
        symbols: np.ndarray,
        forward_returns: np.ndarray,
        forward_labels: np.ndarray,
    ) -> "HistoricalSimilarityRetriever":
        """
        Indexes eligible historical observations with their actual forward outcomes.
        embeddings: [N, embedding_dim]
        trading_dates: [N] ISO date strings or datetime.date
        target_end_dates: [N] ISO date strings indicating when the forward outcome completed
        symbols: [N] stock tickers
        forward_returns: [N] actual forward returns (e.g. 5d, 10d, 20d return)
        forward_labels: [N] actual forward labels in {0: Bearish, 1: Neutral, 2: Bullish}
        """
        self.historical_embeddings = np.asarray(embeddings, dtype=np.float32)
        if self.similarity_metric == "cosine":
            # Pre-normalize embeddings for fast cosine dot-product
            norms = np.linalg.norm(self.historical_embeddings, axis=1, keepdims=True)
            self.historical_embeddings = np.divide(
                self.historical_embeddings,
                np.maximum(norms, 1e-8),
            )

        self.historical_dates = np.asarray(trading_dates)
        self.historical_end_dates = np.asarray(target_end_dates)
        self.historical_symbols = np.asarray(symbols)
        self.historical_returns = np.asarray(forward_returns, dtype=np.float32)
        self.historical_labels = np.asarray(forward_labels, dtype=np.int32)
        self.is_indexed = True
        return self

    def query_single(
        self,
        query_embedding: np.ndarray,
        query_date: str,
        query_symbol: Optional[str] = None,
        k: Optional[int] = None,
        same_symbol_only: bool = False,
    ) -> Dict[str, Any]:
        """
        Retrieves top-K similar historical contexts for a single prediction point.
        Enforces strict point-in-time eligibility: neighbor's forward outcome must have concluded
        strictly BEFORE query_date (historical_end_dates < query_date).
        """
        if not self.is_indexed:
            raise RuntimeError("Historical index has not been built.")

        k_val = k or self.k_neighbors
        q_emb = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)

        # 1. Point-in-time eligibility mask
        pit_mask = self.historical_end_dates < str(query_date)
        if same_symbol_only and query_symbol is not None:
            pit_mask = pit_mask & (self.historical_symbols == query_symbol)

        eligible_indices = np.where(pit_mask)[0]
        if len(eligible_indices) == 0:
            return {
                "k_requested": k_val,
                "k_found": 0,
                "mean_similarity": 0.0,
                "neighbor_bullish_win_rate": 0.0,
                "neighbor_bearish_rate": 0.0,
                "neighbor_neutral_rate": 1.0,
                "neighbor_mean_return_pct": 0.0,
                "similarity_weighted_score": 0.0,
                "neighbors": [],
            }

        # 2. Compute similarity over eligible subset
        cand_embs = self.historical_embeddings[eligible_indices]
        if self.similarity_metric == "cosine":
            q_norm = q_emb / np.maximum(np.linalg.norm(q_emb), 1e-8)
            sims = np.dot(cand_embs, q_norm.T).flatten()
        else:  # euclidean distance transformed into similarity score [0, 1]
            dists = np.linalg.norm(cand_embs - q_emb, axis=1)
            sims = 1.0 / (1.0 + dists)

        # 3. Retrieve top-K
        actual_k = min(k_val, len(sims))
        top_sub_idx = np.argpartition(sims, -actual_k)[-actual_k:]
        top_sub_idx = top_sub_idx[np.argsort(-sims[top_sub_idx])]  # sorted descending

        top_full_idx = eligible_indices[top_sub_idx]
        top_sims = sims[top_sub_idx]

        # 4. Extract neighbor outcome statistics
        top_rets = self.historical_returns[top_full_idx]
        top_lbls = self.historical_labels[top_full_idx]
        top_syms = self.historical_symbols[top_full_idx]
        top_dates = self.historical_dates[top_full_idx]
        top_ends = self.historical_end_dates[top_full_idx]

        bull_count = int(np.sum(top_lbls == 2))
        bear_count = int(np.sum(top_lbls == 0))
        neut_count = int(np.sum(top_lbls == 1))

        dir_vals = np.where(top_lbls == 2, 1.0, np.where(top_lbls == 0, -1.0, 0.0))
        weight_sum = float(np.sum(np.abs(top_sims)))
        weighted_score = (
            float(np.sum(top_sims * dir_vals) / weight_sum) if weight_sum > 0 else 0.0
        )

        neighbors_list = []
        for i in range(actual_k):
            neighbors_list.append(
                {
                    "symbol": str(top_syms[i]),
                    "entry_date": str(top_dates[i]),
                    "target_end_date": str(top_ends[i]),
                    "similarity": round(float(top_sims[i]), 4),
                    "realized_return_pct": round(float(top_rets[i]) * 100.0, 2),
                    "outcome_label": "Bullish" if top_lbls[i] == 2 else ("Bearish" if top_lbls[i] == 0 else "Neutral"),
                }
            )

        return {
            "k_requested": k_val,
            "k_found": actual_k,
            "mean_similarity": round(float(np.mean(top_sims)), 4),
            "neighbor_bullish_win_rate": round(bull_count / actual_k, 4),
            "neighbor_bearish_rate": round(bear_count / actual_k, 4),
            "neighbor_neutral_rate": round(neut_count / actual_k, 4),
            "neighbor_mean_return_pct": round(float(np.mean(top_rets)) * 100.0, 2),
            "similarity_weighted_score": round(weighted_score, 4),
            "neighbors": neighbors_list,
        }

    def batch_extract_similarity_features(
        self,
        query_embeddings: np.ndarray,
        query_dates: Optional[np.ndarray] = None,
        k: Optional[int] = None,
        query_symbols: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """
        Fast vectorized extraction of top-K neighbor directional statistics:
        [frac_bear, frac_neut, frac_bull, mean_similarity, max_similarity].
        Enforces point-in-time eligibility: neighbor end date < query date.
        """
        if not self.is_indexed:
            raise RuntimeError("Index not built.")
        k_val = k or self.k_neighbors
        q_embs = np.asarray(query_embeddings, dtype=np.float32)
        
        # Normalize queries
        q_norms = np.linalg.norm(q_embs, axis=1, keepdims=True)
        q_embs_norm = np.divide(q_embs, np.maximum(q_norms, 1e-8))

        # Check if all query dates are after all index end dates (common in chronological train/val/test)
        all_pit_eligible = True
        if query_dates is not None and len(query_dates) > 0 and self.historical_end_dates is not None:
            min_query_date = str(min(str(d) for d in query_dates))
            max_hist_end = str(max(str(d) for d in self.historical_end_dates))
            all_pit_eligible = min_query_date > max_hist_end

        if all_pit_eligible:
            # Fast vectorized dot product: [N_query, N_hist]
            sims_matrix = np.dot(q_embs_norm, self.historical_embeddings.T)
            # Find top-k for each row
            actual_k = min(k_val, sims_matrix.shape[1])
            top_k_idx = np.argpartition(-sims_matrix, actual_k - 1, axis=1)[:, :actual_k]
            
            # Sort top-k by descending similarity
            row_idx = np.arange(len(q_embs))[:, None]
            sub_sims = sims_matrix[row_idx, top_k_idx]
            sort_order = np.argsort(-sub_sims, axis=1)
            top_k_idx_sorted = top_k_idx[row_idx, sort_order]
            top_sims_sorted = sub_sims[row_idx, sort_order]

            # Neighbor labels
            top_labels = self.historical_labels[top_k_idx_sorted]  # [N_query, actual_k]

            frac_bear = np.mean(top_labels == 0, axis=1)
            frac_neut = np.mean(top_labels == 1, axis=1)
            frac_bull = np.mean(top_labels == 2, axis=1)
            mean_sim = np.mean(top_sims_sorted, axis=1)
            max_sim = top_sims_sorted[:, 0]

            out = np.column_stack([frac_bear, frac_neut, frac_bull, mean_sim, max_sim])
            # Ensure valid probability distribution on the first 3 columns
            prob_sum = out[:, :3].sum(axis=1, keepdims=True)
            prob_sum[prob_sum == 0] = 1.0
            out[:, :3] = out[:, :3] / prob_sum
            return out.astype(np.float32)
        else:
            # Fallback row-by-row with strict PIT filter per row
            out = np.zeros((len(q_embs), 5), dtype=np.float32)
            for i in range(len(q_embs)):
                res = self.query_single(q_embs[i], str(query_dates[i]) if query_dates is not None else "2999-01-01", k=k_val)
                out[i, 0] = res["neighbor_bearish_rate"]
                out[i, 1] = res["neighbor_neutral_rate"]
                out[i, 2] = res["neighbor_bullish_win_rate"]
                out[i, 3] = res["mean_similarity"]
                out[i, 4] = res["neighbors"][0]["similarity"] if res["neighbors"] else 0.0
            return out

    def batch_extract_neighbor_features(
        self,
        query_embeddings: np.ndarray,
        query_dates: np.ndarray,
        query_symbols: Optional[np.ndarray] = None,
        k: Optional[int] = None,
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Fast batch extraction of historical similarity statistics for use as meta-features in fusion.
        Returns: matrix [N, 5] of [neighbor_mean_sim, neighbor_bullish_wr, neighbor_bearish_rate,
                                   neighbor_mean_ret, similarity_weighted_score]
        """
        feature_names = [
            f"sim_mean_k{k or self.k_neighbors}",
            f"sim_bullish_rate_k{k or self.k_neighbors}",
            f"sim_bearish_rate_k{k or self.k_neighbors}",
            f"sim_mean_return_k{k or self.k_neighbors}",
            f"sim_weighted_directional_score_k{k or self.k_neighbors}",
        ]
        n_queries = len(query_embeddings)
        out_matrix = np.zeros((n_queries, len(feature_names)), dtype=np.float32)

        for i in range(n_queries):
            q_emb = query_embeddings[i]
            q_date = str(query_dates[i])
            q_sym = str(query_symbols[i]) if query_symbols is not None else None
            res = self.query_single(q_emb, q_date, q_sym, k=k)

            out_matrix[i, 0] = res["mean_similarity"]
            out_matrix[i, 1] = res["neighbor_bullish_win_rate"]
            out_matrix[i, 2] = res["neighbor_bearish_rate"]
            out_matrix[i, 3] = res["neighbor_mean_return_pct"] / 100.0
            out_matrix[i, 4] = res["similarity_weighted_score"]

        return out_matrix, feature_names
