"""
Multi-Horizon Absolute & KSE-100 Excess-Return Targets + Exact Target-End-Date Purging
(Issues #23, #25, #27, #28).
- Generates targets across 1, 3, 5, 10, and 20 trading-day horizons (#23).
- Supports both absolute returns and KSE-100-adjusted excess returns (#25).
- Supports actionable entry price alignment (`close` after pre-close cutoff or `next_open`) (#28).
- Purges training and validation sets using exact per-sample `target_end_date < next_split_start`
  rather than fixed calendar-day heuristics (#27).
"""

from __future__ import annotations

import math
from typing import Any, Dict, Sequence, Tuple

import numpy as np
import pandas as pd

HORIZONS: Tuple[int, ...] = (1, 3, 5, 10, 20)
PSX_TX_COST_ROUNDTRIP = 0.0050
VOL_MULTIPLIER_K = 0.35


def add_multi_horizon_targets(
    stock_df: pd.DataFrame,
    kse100_close_by_date: Dict[Any, float],
    horizons: Sequence[int] = HORIZONS,
    entry_mode: str = "close",
) -> pd.DataFrame:
    """
    Adds forward absolute return, KSE-100 excess return, volatility-calibrated 3-class
    direction labels, and exact `target_end_date_{h}d` columns per symbol.
    `stock_df` must contain: `symbol`, `trading_date`, `close`, `vol_20d` (optional `open`).
    """
    parts = []
    for sym, grp in stock_df.sort_values(["symbol", "trading_date"]).groupby("symbol", sort=False):
        g = grp.reset_index(drop=True).copy()
        n = len(g)
        dates = g["trading_date"].tolist()
        closes = g["close"].to_numpy(dtype=np.float64)
        opens = g["open"].to_numpy(dtype=np.float64) if "open" in g.columns else closes
        vols = g["vol_20d"].fillna(0.02).to_numpy(dtype=np.float64)
        kse_arr = np.array([kse100_close_by_date.get(d, np.nan) for d in dates], dtype=np.float64)

        for h in horizons:
            abs_ret = np.full(n, np.nan, dtype=np.float64)
            exc_ret = np.full(n, np.nan, dtype=np.float64)
            abs_lbl = np.full(n, np.nan, dtype=np.float64)
            exc_lbl = np.full(n, np.nan, dtype=np.float64)
            end_dates = [None] * n

            for i in range(n):
                if entry_mode == "next_open":
                    entry_i = i + 1
                    exit_i = i + 1 + h
                    if exit_i >= n:
                        continue
                    p_entry = opens[entry_i] if opens[entry_i] > 0 else closes[entry_i]
                    p_exit = closes[exit_i]
                    k_entry = kse_arr[entry_i]
                    k_exit = kse_arr[exit_i]
                else:
                    entry_i = i
                    exit_i = i + h
                    if exit_i >= n:
                        continue
                    p_entry = closes[entry_i]
                    p_exit = closes[exit_i]
                    k_entry = kse_arr[entry_i]
                    k_exit = kse_arr[exit_i]

                if p_entry <= 0 or p_exit <= 0:
                    continue

                end_dates[i] = dates[exit_i]
                r_abs = math.log(p_exit / p_entry)
                abs_ret[i] = r_abs

                thresh = PSX_TX_COST_ROUNDTRIP + VOL_MULTIPLIER_K * max(float(vols[i]), 0.005) * math.sqrt(float(h))
                if r_abs <= -thresh:
                    abs_lbl[i] = 0
                elif r_abs >= thresh:
                    abs_lbl[i] = 2
                else:
                    abs_lbl[i] = 1

                if not np.isnan(k_entry) and not np.isnan(k_exit) and k_entry > 0 and k_exit > 0:
                    r_kse = math.log(k_exit / k_entry)
                    r_exc = r_abs - r_kse
                    exc_ret[i] = r_exc
                    if r_exc <= -thresh:
                        exc_lbl[i] = 0
                    elif r_exc >= thresh:
                        exc_lbl[i] = 2
                    else:
                        exc_lbl[i] = 1

            g[f"target_end_date_{h}d"] = end_dates
            g[f"fwd_abs_ret_{h}d"] = abs_ret
            g[f"fwd_excess_ret_{h}d"] = exc_ret
            g[f"target_abs_dir_{h}d"] = abs_lbl
            g[f"target_excess_dir_{h}d"] = exc_lbl

        parts.append(g)

    return pd.concat(parts, ignore_index=True) if parts else stock_df.copy()


def assign_target_end_purged_splits(
    df: pd.DataFrame,
    horizon: int,
    train_end: str = "2021-12-31",
    val_end: str = "2024-06-28",
    min_date: str | None = None,
) -> pd.Series:
    """
    Purges Train and Val samples using ACTUAL per-sample `target_end_date_{horizon}d` (#27):
      - Any train row whose `target_end_date >= first_val_date` is marked `PURGE_TRAIN_VAL`.
      - Any val row whose `target_end_date >= first_test_date` is marked `PURGE_VAL_TEST`.
      - Guarantees strict mathematical zero-overlap for any horizon `h`.
    """
    td = pd.to_datetime(df["trading_date"]).dt.date
    end_col = f"target_end_date_{horizon}d"
    if end_col not in df.columns:
        raise ValueError(f"Missing required column {end_col} for target-end-date purging.")
    tend = pd.to_datetime(df[end_col], errors="coerce").dt.date

    t_cut = pd.to_datetime(train_end).date()
    v_cut = pd.to_datetime(val_end).date()
    m_cut = pd.to_datetime(min_date).date() if min_date else None

    val_dates = td[(td > t_cut) & (td <= v_cut)]
    test_dates = td[td > v_cut]
    val_start = val_dates.min() if len(val_dates) else None
    test_start = test_dates.min() if len(test_dates) else None

    labels = pd.Series("INVALID", index=df.index, dtype="object")

    for idx in df.index:
        d = td.iat[idx]
        te = tend.iat[idx]
        if pd.isna(te):
            labels.iat[idx] = "NO_TARGET"
            continue
        if m_cut is not None and d < m_cut:
            labels.iat[idx] = "PRE_WINDOW"
            continue
        if d <= t_cut:
            if val_start is not None and te >= val_start:
                labels.iat[idx] = "PURGE_TRAIN_VAL"
            else:
                labels.iat[idx] = "TRAIN"
        elif d <= v_cut:
            if test_start is not None and te >= test_start:
                labels.iat[idx] = "PURGE_VAL_TEST"
            else:
                labels.iat[idx] = "VAL"
        else:
            labels.iat[idx] = "TEST"

    return labels
