"""
PSXpert Comprehensive Multi-Horizon, Excess-Return, Fundamental-2022+,
Leaf-Sweep & Gradient-Booster Comparison Runner (Issues #17-#30).

Addresses:
  #17 - Rich recency/intensity/volume/event-type sentiment features
  #18 - min_samples_leaf sweep {20, 50, 100, 200} on chronological validation
  #19 - Time-series-aware Optuna hyperparameter tuning on validation
  #20 - Fundamental-only single-class collapse diagnosis (no constant fallback imputation)
  #21 - Separate 2022+ dense-fundamental regime experiment vs full 2002-2026 history
  #22 - Explicit FEATURE_REGISTRY whitelist (zero automatic column sniffing)
  #23 - Multi-horizon evaluation across 1, 3, 5, 10, and 20 trading days
  #24 - Explicit news availability & frequency features (NaN != Neutral 0.0)
  #25 - KSE-100-adjusted excess-return targets vs absolute-return targets
  #26 - Identical-condition HistGradientBoosting vs LightGBM vs CatBoost comparison
  #27 - Exact per-sample target_end_date purging
  #28 - PSX 15:00 PKT trading-hour news alignment + actionable next_open/close entry
  #29 - Macro-F1, Balanced Accuracy, MCC, and per-class recall reporting
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.utils.class_weight import compute_sample_weight

from src.ml.model_tuning import (
    compare_gradient_boosters,
    evaluate_comprehensive_metrics,
    sweep_min_samples_leaf,
)
from src.predictive_data.feature_registry import get_whitelisted_features, validate_feature_whitelist
from src.predictive_data.purged_targets import (
    HORIZONS,
    add_multi_horizon_targets,
    assign_target_end_purged_splits,
)
from src.sentiment.feature_engineering import build_rich_sentiment_features

CLEAN_DIR = Path("data/cleaned")
REPORT_DIR = Path("reports/model_evaluation")
ARTIFACT_DIR = Path("artifacts/v2_benchmarks")


def build_clean_multimodal_frame(
    max_symbols: int | None = None,
    entry_mode: str = "close",
) -> pd.DataFrame:
    cal_df = pd.read_csv(CLEAN_DIR / "kse100_calendar_clean.csv")
    cal_df["trading_date"] = pd.to_datetime(cal_df["date"]).dt.date
    kse_map = dict(zip(cal_df["trading_date"], cal_df["close"].astype(float)))
    trading_dates = sorted(kse_map.keys())

    px = pd.read_csv(CLEAN_DIR / "kse100_stocks_historical_clean.csv", low_memory=False)
    px["trading_date"] = pd.to_datetime(px["trading_date"]).dt.date
    px["close"] = px["adjusted_close"].astype(float)
    if "open" not in px.columns:
        px["open"] = px["close"]
    else:
        px["open"] = pd.to_numeric(px["open"], errors="coerce").fillna(px["close"])
    px["volume"] = pd.to_numeric(px["volume"], errors="coerce").fillna(0.0)

    if max_symbols:
        top_syms = px["symbol"].value_counts().head(max_symbols).index.tolist()
        px = px[px["symbol"].isin(top_syms)].copy()

    # Load PIT fundamentals WITHOUT constant fallback defaults (#20)
    fund_path = CLEAN_DIR / "kse100_fundamentals_annual_clean.csv"
    fund_by_sym: Dict[str, List[Dict[str, Any]]] = {}
    if fund_path.exists():
        fdf = pd.read_csv(fund_path)
        for _, r in fdf.iterrows():
            pub = str(r.get("publication_date", "")).strip()
            if not pub or pub.lower() == "nan":
                continue
            try:
                pub_d = pd.to_datetime(pub).date()
            except Exception:
                continue
            net_p = pd.to_numeric(r.get("net_profit_after_tax"), errors="coerce")
            eq = pd.to_numeric(r.get("shareholders_equity"), errors="coerce")
            rev = pd.to_numeric(r.get("revenue_sales"), errors="coerce")
            debt = pd.to_numeric(r.get("total_debt"), errors="coerce")
            eps = pd.to_numeric(r.get("eps_basic"), errors="coerce")
            sh = pd.to_numeric(r.get("common_shares_outstanding"), errors="coerce")
            fcf = pd.to_numeric(r.get("free_cash_flow"), errors="coerce")

            fund_by_sym.setdefault(str(r["symbol"]).upper(), []).append(
                {
                    "pub_date": pub_d,
                    "eps": float(eps) if pd.notna(eps) else np.nan,
                    "roe": float(net_p / eq) if (pd.notna(net_p) and pd.notna(eq) and abs(eq) > 1e-6) else np.nan,
                    "net_margin": float(net_p / rev) if (pd.notna(net_p) and pd.notna(rev) and abs(rev) > 1e-6) else np.nan,
                    "de_ratio": float(debt / eq) if (pd.notna(debt) and pd.notna(eq) and abs(eq) > 1e-6) else np.nan,
                    "fcf_margin": float(fcf / rev) if (pd.notna(fcf) and pd.notna(rev) and abs(rev) > 1e-6) else np.nan,
                    "bvps": float(eq / sh) if (pd.notna(eq) and pd.notna(sh) and sh > 1e-6) else np.nan,
                }
            )
        for sym in fund_by_sym:
            fund_by_sym[sym].sort(key=lambda x: x["pub_date"])

    # Compute strictly causal technical & PIT fundamental features per symbol
    kse_series = pd.Series(kse_map).sort_index()
    kse_ret_5 = np.log(kse_series / kse_series.shift(5)).to_dict()
    kse_ret_20 = np.log(kse_series / kse_series.shift(20)).to_dict()

    frames: List[pd.DataFrame] = []
    for sym, grp in px.sort_values(["symbol", "trading_date"]).groupby("symbol", sort=False):
        g = grp.drop_duplicates(subset=["trading_date"]).reset_index(drop=True)
        if len(g) < 260:
            continue

        c = g["close"]
        v = g["volume"]
        log_r = np.log(c.clip(lower=1e-4) / c.shift(1).clip(lower=1e-4))
        g["ret_1d"] = log_r
        g["ret_3d"] = np.log(c.clip(lower=1e-4) / c.shift(3).clip(lower=1e-4))
        g["ret_5d"] = np.log(c.clip(lower=1e-4) / c.shift(5).clip(lower=1e-4))
        g["ret_10d"] = np.log(c.clip(lower=1e-4) / c.shift(10).clip(lower=1e-4))
        g["ret_20d"] = np.log(c.clip(lower=1e-4) / c.shift(20).clip(lower=1e-4))
        g["ret_60d"] = np.log(c.clip(lower=1e-4) / c.shift(60).clip(lower=1e-4))

        g["vol_5d"] = log_r.rolling(5, min_periods=5).std()
        g["vol_20d"] = log_r.rolling(20, min_periods=15).std()
        g["vol_ratio_5_20"] = g["vol_5d"] / g["vol_20d"].replace(0.0, np.nan)

        sma10 = c.rolling(10, min_periods=10).mean()
        sma50 = c.rolling(50, min_periods=40).mean()
        sma200 = c.rolling(200, min_periods=150).mean()
        g["sma_10_50_ratio"] = sma10 / sma50.replace(0.0, np.nan)
        g["sma_50_200_ratio"] = sma50 / sma200.replace(0.0, np.nan)

        delta = c.diff()
        avg_g = delta.clip(lower=0.0).ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
        avg_l = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
        g["rsi_14"] = 100.0 - (100.0 / (1.0 + (avg_g / avg_l.replace(0.0, np.nan))))

        v_mean_20 = v.rolling(20, min_periods=10).mean()
        g["volume_surge_20d"] = v / v_mean_20.replace(0.0, np.nan)
        roll_max_252 = c.rolling(252, min_periods=60).max()
        g["dist_to_high_252d"] = (c / roll_max_252.replace(0.0, np.nan)) - 1.0

        g["kse100_rel_ret_5d"] = g["ret_5d"] - g["trading_date"].map(kse_ret_5)
        g["kse100_rel_ret_20d"] = g["ret_20d"] - g["trading_date"].map(kse_ret_20)

        # Strictly Point-in-Time Fundamentals (missing stays NaN, NOT fake constant!)
        f_list = fund_by_sym.get(sym, [])
        n = len(g)
        has_f = np.zeros(n, dtype=np.int8)
        f_eps = np.full(n, np.nan)
        f_roe = np.full(n, np.nan)
        f_nm = np.full(n, np.nan)
        f_de = np.full(n, np.nan)
        f_fcf = np.full(n, np.nan)
        f_pe = np.full(n, np.nan)
        f_pb = np.full(n, np.nan)
        f_days = np.full(n, np.nan)

        f_ptr = 0
        curr = None
        dates_arr = g["trading_date"].tolist()
        closes_arr = c.to_numpy()
        for i in range(n):
            dt_i = dates_arr[i]
            while f_ptr < len(f_list) and f_list[f_ptr]["pub_date"] <= dt_i:
                curr = f_list[f_ptr]
                f_ptr += 1
            if curr is not None:
                has_f[i] = 1
                f_eps[i] = curr["eps"]
                f_roe[i] = curr["roe"]
                f_nm[i] = curr["net_margin"]
                f_de[i] = curr["de_ratio"]
                f_fcf[i] = curr["fcf_margin"]
                f_days[i] = float((dt_i - curr["pub_date"]).days)
                if pd.notna(curr["eps"]) and curr["eps"] > 0.05:
                    f_pe[i] = min(100.0, closes_arr[i] / curr["eps"])
                if pd.notna(curr["bvps"]) and curr["bvps"] > 0.1:
                    f_pb[i] = min(20.0, closes_arr[i] / curr["bvps"])

        g["has_fundamental_data"] = has_f
        g["fund_eps"] = f_eps
        g["fund_roe"] = f_roe
        g["fund_net_margin"] = f_nm
        g["fund_de_ratio"] = f_de
        g["fund_fcf_margin"] = f_fcf
        g["fund_pe_pit"] = f_pe
        g["fund_pb_pit"] = f_pb
        g["fund_days_since_filing"] = f_days
        frames.append(g)

    panel = pd.concat(frames, ignore_index=True)

    # Merge rich PSX-cutoff aligned sentiment features (#17, #24, #28)
    news_src = CLEAN_DIR / "financial_news_v2.csv"
    if not news_src.exists():
        news_src = Path("data/news/news data/processed/master_news_corpus_complete.csv")
    if news_src.exists():
        ndf = pd.read_csv(news_src, low_memory=False)
        if "sentiment_score" not in ndf.columns:
            # Score quickly via LexiconFinancialAnalyzer if FinBERT scores not yet attached
            from src.sentiment.lexicon_baseline import LexiconFinancialAnalyzer

            lex = LexiconFinancialAnalyzer()
            ndf["sentiment_score"] = [
                lex.analyze(f"{h}. {str(b)[:300]}")["sentiment_score"]
                for h, b in zip(ndf.get("headline", ""), ndf.get("article_text", ndf.get("summary", "")))
            ]
        sent_df = build_rich_sentiment_features(
            ndf,
            trading_dates=trading_dates,
            symbols=panel["symbol"].unique().tolist(),
        )
        panel = panel.merge(sent_df, on=["symbol", "trading_date"], how="left")
    else:
        for col in get_whitelisted_features(["sentiment"]):
            panel[col] = 0 if (col.startswith("has_") or "count" in col or col.startswith("evt_")) else np.nan

    # Add multi-horizon absolute & KSE-100 excess-return targets (#23, #25, #27)
    panel = add_multi_horizon_targets(panel, kse_map, horizons=HORIZONS, entry_mode=entry_mode)
    return panel


def diagnose_fundamentals_and_2022_regime(panel: pd.DataFrame) -> Dict[str, Any]:
    """Issues #20 & #21: Audits missingness by year and tests fundamental-only on 2022+."""
    work = panel.copy()
    work["year"] = pd.to_datetime(work["trading_date"]).dt.year
    missing_by_year = (
        work.groupby("year")["has_fundamental_data"]
        .agg(rows="count", coverage_pct=lambda s: round(float(s.mean() * 100.0), 2))
        .reset_index()
        .to_dict(orient="records")
    )

    fund_cols = validate_feature_whitelist(get_whitelisted_features(["fundamental"]), ["fundamental"])
    out: Dict[str, Any] = {"coverage_by_year": missing_by_year, "experiments": {}}

    for regime_name, min_dt, tr_end, val_end in (
        ("full_history_2002_2026", None, "2021-12-31", "2024-06-28"),
        ("dense_fundamentals_2022_2026", "2022-01-01", "2024-06-28", "2025-06-30"),
    ):
        splits = assign_target_end_purged_splits(work, horizon=5, train_end=tr_end, val_end=val_end, min_date=min_dt)
        sub = work.assign(_split=splits).dropna(subset=["target_excess_dir_5d"])
        tr = sub[sub["_split"] == "TRAIN"]
        va = sub[sub["_split"] == "VAL"]
        te = sub[sub["_split"] == "TEST"]
        if len(tr) < 100 or len(te) < 50:
            continue

        X_tr_raw, y_tr = tr[fund_cols].to_numpy(dtype=np.float64), tr["target_excess_dir_5d"].astype(int).to_numpy()
        X_va_raw, y_va = va[fund_cols].to_numpy(dtype=np.float64), va["target_excess_dir_5d"].astype(int).to_numpy()
        X_te_raw, y_te = te[fund_cols].to_numpy(dtype=np.float64), te["target_excess_dir_5d"].astype(int).to_numpy()

        usable_mask = np.array([
            np.sum(~np.isnan(X_tr_raw[:, j])) >= 5 and float(np.nanstd(X_tr_raw[:, j])) > 1e-12
            for j in range(X_tr_raw.shape[1])
        ])
        usable_cols = [c for c, ok in zip(fund_cols, usable_mask) if ok]
        if not usable_cols:
            out["experiments"][regime_name] = {
                "split_sizes": {"train": len(tr), "val": len(va), "test": len(te)},
                "train_fundamental_coverage_pct": round(float(tr["has_fundamental_data"].mean() * 100.0), 2),
                "status": "skipped_zero_usable_fundamental_features_in_train",
            }
            continue
        X_tr, X_va, X_te = X_tr_raw[:, usable_mask], X_va_raw[:, usable_mask], X_te_raw[:, usable_mask]

        clf = HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.04,
            max_depth=5,
            min_samples_leaf=50,
            l2_regularization=1.0,
            early_stopping=True,
            random_state=42,
        )
        clf.fit(X_tr, y_tr, sample_weight=compute_sample_weight("balanced", y_tr))
        te_probs = clf.predict_proba(X_te)
        te_preds = np.argmax(te_probs, axis=1)
        m = evaluate_comprehensive_metrics(y_te, te_preds, te_probs)

        perm = permutation_importance(clf, X_va[: min(4000, len(X_va))], y_va[: min(4000, len(y_va))], scoring="f1_macro", n_repeats=3, random_state=42)
        imp = sorted(
            [{"feature": c, "importance_mean": round(float(v), 5)} for c, v in zip(usable_cols, perm.importances_mean)],
            key=lambda x: x["importance_mean"],
            reverse=True,
        )

        out["experiments"][regime_name] = {
            "split_sizes": {"train": len(tr), "val": len(va), "test": len(te)},
            "train_fundamental_coverage_pct": round(float(tr["has_fundamental_data"].mean() * 100.0), 2),
            "test_metrics": m,
            "top_feature_importances": imp[:6],
        }

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full multi-horizon, excess-return, and booster comparison")
    parser.add_argument("--max-symbols", type=int, default=40, help="Symbols subset for fast benchmark (0 = all)")
    parser.add_argument("--n-trials", type=int, default=6, help="Optuna trials per gradient booster")
    parser.add_argument("--entry-mode", choices=["close", "next_open"], default="next_open")
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Building whitelisted multimodal panel with PSX trading-hour alignment & multi-horizon excess targets...")
    panel = build_clean_multimodal_frame(
        max_symbols=args.max_symbols if args.max_symbols > 0 else None,
        entry_mode=args.entry_mode,
    )
    print(f"   Panel built: {len(panel):,} rows across {panel['symbol'].nunique()} symbols.")

    print("2. Diagnosing Fundamental-Only model & 2022+ dense-fundamental regime (#20, #21)...")
    fund_diag = diagnose_fundamentals_and_2022_regime(panel)

    # 3. Multi-horizon (1, 3, 5, 10, 20d) & Absolute vs KSE-100 Excess Return comparison (#17, #23, #24, #25, #27)
    print("3. Running Multi-Horizon (1, 3, 5, 10, 20d) Absolute vs Excess-Return & Sentiment Ablation...")
    tech_cols = validate_feature_whitelist(get_whitelisted_features(["technical"]), ["technical"])
    tri_cols = validate_feature_whitelist(get_whitelisted_features(["technical", "fundamental", "sentiment"]), ["technical", "fundamental", "sentiment"])
    tech_sent_cols = validate_feature_whitelist(get_whitelisted_features(["technical", "sentiment"]), ["technical", "sentiment"])

    horizon_results: Dict[str, Any] = {}
    for h in HORIZONS:
        splits = assign_target_end_purged_splits(panel, horizon=h, train_end="2021-12-31", val_end="2024-06-28")
        p_h = panel.assign(_split=splits)
        horizon_results[f"{h}d"] = {}

        for target_kind, col_name in (("absolute", f"target_abs_dir_{h}d"), ("kse100_excess", f"target_excess_dir_{h}d")):
            sub = p_h.dropna(subset=[col_name])
            tr = sub[sub["_split"] == "TRAIN"]
            te = sub[sub["_split"] == "TEST"]
            # Stride training rows by max(1, min(h, 5)) to limit overlapping target autocorrelation
            tr_sub = tr.iloc[:: max(1, min(h, 5))]
            if len(tr_sub) < 200 or len(te) < 100:
                continue

            kind_out = {}
            for cfg_name, fcols in (("tech_only", tech_cols), ("tech_plus_sentiment", tech_sent_cols), ("trimodal", tri_cols)):
                X_tr_raw = tr_sub[fcols].to_numpy(dtype=np.float64)
                X_te_raw = te[fcols].to_numpy(dtype=np.float64)
                usable = np.array([np.sum(~np.isnan(X_tr_raw[:, j])) >= 5 and float(np.nanstd(X_tr_raw[:, j])) > 1e-12 for j in range(X_tr_raw.shape[1])])
                X_tr, X_te = X_tr_raw[:, usable], X_te_raw[:, usable]
                y_tr = tr_sub[col_name].astype(int).to_numpy()
                y_te = te[col_name].astype(int).to_numpy()
                clf = HistGradientBoostingClassifier(
                    max_iter=200,
                    learning_rate=0.04,
                    max_depth=6,
                    min_samples_leaf=50,
                    l2_regularization=1.0,
                    early_stopping=True,
                    random_state=42,
                )
                clf.fit(X_tr, y_tr, sample_weight=compute_sample_weight("balanced", y_tr))
                probs = clf.predict_proba(X_te)
                kind_out[cfg_name] = evaluate_comprehensive_metrics(y_te, np.argmax(probs, axis=1), probs)

            horizon_results[f"{h}d"][target_kind] = kind_out

    # 4. Leaf sweep {20, 50, 100, 200} & HistGB vs LightGBM vs CatBoost on 5d KSE-100 Excess Return (#18, #19, #26)
    print("4. Sweeping min_samples_leaf {20, 50, 100, 200} & comparing HistGB / LightGBM / CatBoost...")
    splits_5 = assign_target_end_purged_splits(panel, horizon=5, train_end="2021-12-31", val_end="2024-06-28")
    sub5 = panel.assign(_split=splits_5).dropna(subset=["target_excess_dir_5d"])
    tr5 = sub5[sub5["_split"] == "TRAIN"].iloc[::5]
    va5 = sub5[sub5["_split"] == "VAL"]
    te5 = sub5[sub5["_split"] == "TEST"]

    # Verify strict target_end_date purging mathematically (#27)
    max_tr_end = pd.to_datetime(tr5["target_end_date_5d"]).max()
    min_va_date = pd.to_datetime(va5["trading_date"]).min()
    max_va_end = pd.to_datetime(va5["target_end_date_5d"]).max()
    min_te_date = pd.to_datetime(te5["trading_date"]).min()
    assert max_tr_end < min_va_date, f"Train target end {max_tr_end} leaked into val start {min_va_date}!"
    assert max_va_end < min_te_date, f"Val target end {max_va_end} leaked into test start {min_te_date}!"

    X_tr5_raw = tr5[tri_cols].to_numpy(dtype=np.float64)
    X_va5_raw = va5[tri_cols].to_numpy(dtype=np.float64)
    X_te5_raw = te5[tri_cols].to_numpy(dtype=np.float64)
    usable5 = np.array([np.sum(~np.isnan(X_tr5_raw[:, j])) >= 5 and float(np.nanstd(X_tr5_raw[:, j])) > 1e-12 for j in range(X_tr5_raw.shape[1])])
    tri_cols_active = [c for c, ok in zip(tri_cols, usable5) if ok]
    X_tr5, X_va5, X_te5 = X_tr5_raw[:, usable5], X_va5_raw[:, usable5], X_te5_raw[:, usable5]
    y_tr5 = tr5["target_excess_dir_5d"].astype(int).to_numpy()
    y_va5 = va5["target_excess_dir_5d"].astype(int).to_numpy()
    y_te5 = te5["target_excess_dir_5d"].astype(int).to_numpy()

    leaf_sweep = sweep_min_samples_leaf(X_tr5, y_tr5, X_va5, y_va5, leaf_values=(20, 50, 100, 200))
    booster_cmp = compare_gradient_boosters(X_tr5, y_tr5, X_va5, y_va5, X_te5, y_te5, n_trials=args.n_trials)

    # Save best validation-selected model artifact
    winner_name = booster_cmp["selected_by_validation"]
    if winner_name and winner_name in booster_cmp["fitted_models"]:
        joblib.dump(
            {
                "model_type": winner_name,
                "model": booster_cmp["fitted_models"][winner_name],
                "feature_whitelist": tri_cols,
                "horizon": "5d",
                "target": "target_excess_dir_5d",
                "entry_mode": args.entry_mode,
                "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            },
            ARTIFACT_DIR / "best_excess_5d_model.joblib",
        )

    final_report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "entry_mode": args.entry_mode,
        "symbols_evaluated": int(panel["symbol"].nunique()),
        "feature_whitelist_count": len(tri_cols),
        "purging_verification": {
            "max_train_target_end_5d": str(max_tr_end.date()),
            "min_val_date": str(min_va_date.date()),
            "max_val_target_end_5d": str(max_va_end.date()),
            "min_test_date": str(min_te_date.date()),
            "zero_overlap_verified": True,
        },
        "fundamental_diagnosis": fund_diag,
        "multi_horizon_ablation": horizon_results,
        "min_samples_leaf_sweep": leaf_sweep,
        "booster_comparison": {
            "selected_by_validation": booster_cmp["selected_by_validation"],
            "models": booster_cmp["models"],
        },
    }

    json_out = REPORT_DIR / "comprehensive_benchmark_v2.json"
    with json_out.open("w", encoding="utf-8") as fh:
        json.dump(final_report, fh, indent=2)

    print(f"Saved comprehensive v2 benchmark -> {json_out}")
    print("Winner by validation:", winner_name)
    print("Leaf sweep best min_samples_leaf:", leaf_sweep["best_min_samples_leaf"], "Val Macro-F1:", leaf_sweep["best_val_macro_f1"])


if __name__ == "__main__":
    main()
