"""
Comprehensive Verification Suite covering all 6 remediation phases (Issues #1-#30).
Tests:
  - Phase 1: URL-slug rejection, Trafilatura/BS4 extraction, separate published_at/ingested_at,
             domain relevance filter, date-windowed canonical/semantic dedup, HTTP retry/logging.
  - Phase 2: Disambiguated entity linking, ABSA ±1-sentence context extraction, target formatting,
             language distribution audit, Cohen's Kappa IAA evaluator.
  - Phase 3: Chronological event-grouped Train/Val/Test split zero-overlap, class weights,
             event-grouped temperature calibration zero-overlap.
  - Phase 4: Explicit FEATURE_REGISTRY whitelist enforcement, rich sentiment features,
             strict NaN vs 0.0 neutral/no-news separation.
  - Phase 5: PSX 15:00 PKT trading-hour news alignment, multi-horizon (1,3,5,10,20d) absolute
             & KSE-100 excess-return targets, exact target_end_date purging zero-leakage.
  - Phase 6: Comprehensive imbalanced metrics (Macro-F1, Balanced Acc, MCC, per-class recall),
             min_samples_leaf sweep {20,50,100,200}, and booster comparison.
"""

from __future__ import annotations

from datetime import date, timedelta
import numpy as np
import pandas as pd
import pytest

from src.scrapers.article_extractor import (
    extract_article_from_html,
    is_url_slug_headline,
    normalize_timestamp_pkt,
)
from src.sentiment.deduplicator import canonicalize_url, deduplicate_articles
from src.sentiment.domain_filter import score_financial_relevance
from src.sentiment.entity_matcher import EntityMatcher
from src.sentiment.feature_engineering import (
    align_news_to_psx_trading_date,
    build_rich_sentiment_features,
)
from src.sentiment.finbert_analyzer import format_target_sentiment_input
from src.sentiment.finbert_calibrator import fit_event_grouped_calibrator
from src.sentiment.finbert_trainer import compute_class_weights, make_leak_free_event_splits
from src.sentiment.language_router import audit_language_distribution, detect_language
from src.predictive_data.feature_registry import get_whitelisted_features, validate_feature_whitelist
from src.predictive_data.purged_targets import (
    HORIZONS,
    add_multi_horizon_targets,
    assign_target_end_purged_splits,
)
from src.ml.model_tuning import (
    compare_gradient_boosters,
    evaluate_comprehensive_metrics,
    sweep_min_samples_leaf,
)
from scripts.evaluate_inter_annotator import evaluate_agreement


# ---- Phase 1 Tests (#1-#6, #8) ----
def test_phase1_slug_rejection_and_html_extraction():
    url = "https://www.dawn.com/news/123456/kse-100-rallies-1200-points-on-imf-approval"
    assert is_url_slug_headline("kse 100 rallies 1200 points on imf approval", url)
    assert not is_url_slug_headline("KSE-100 rallies 1,200 points on IMF approval", url)

    html = """
    <html><head>
      <meta property="article:published_time" content="2026-10-12T10:30:00+05:00" />
      <meta name="description" content="PSX surged after IMF staff-level agreement." />
    </head><body>
      <h1>KSE-100 Rallies 1,200 Points on IMF Approval</h1>
      <article><div class="story__content">
        <p>The Pakistan Stock Exchange rallied sharply on Monday as investor confidence surged following the IMF announcement and strong banking earnings across HBL and MEBL.</p>
        <p>Analysts noted commercial banks and exploration firms led gains with heavy market turnover exceeding PKR 25 billion during the session.</p>
      </div></article>
    </body></html>
    """
    rec = extract_article_from_html(html, url=url, publisher="Dawn Business")
    assert rec["is_real_headline"] is True
    assert "KSE-100 Rallies" in rec["headline"]
    assert rec["has_full_body"] is True
    assert rec["timestamp_precision"] == "exact_datetime"
    assert rec["published_at"].startswith("2026-10-12T10:30:00")
    assert rec["ingested_at"] != rec["published_at"]


def test_phase1_timestamp_precision_separation():
    ts_exact, p_exact = normalize_timestamp_pkt("2026-10-12T14:15:00+05:00")
    assert p_exact == "exact_datetime" and "14:15:00" in ts_exact
    ts_date, p_date = normalize_timestamp_pkt("2026-10-12 00:00:00")
    assert p_date == "date_only" and ts_date == "2026-10-12"
    ts_miss, p_miss = normalize_timestamp_pkt("")
    assert p_miss == "missing" and ts_miss is None


def test_phase1_financial_domain_filter():
    fin = score_financial_relevance("Meezan Bank posts 42% jump in quarterly EPS and declares Rs 7 dividend", url="https://www.brecorder.com/markets/stocks/1")
    non_fin = score_financial_relevance("Babar Azam scores century in PSL cricket match against Lahore", url="https://www.dawn.com/sport/cricket/2")
    assert fin["is_financial_relevant"] is True
    assert non_fin["is_financial_relevant"] is False


def test_phase1_date_aware_deduplication_preserves_recurring_news():
    assert canonicalize_url("https://www.dawn.com/news/100/?utm_source=twitter&fbclid=1") == "https://dawn.com/news/100"
    articles = [
        {"url": "https://dawn.com/news/1?utm_source=a", "headline": "SBP keeps policy rate unchanged at 12%", "published_at": "2026-01-25", "article_text": "State Bank of Pakistan kept rate unchanged in January policy."},
        {"url": "https://dawn.com/news/1", "headline": "SBP keeps policy rate unchanged at 12%", "published_at": "2026-01-25", "article_text": "State Bank of Pakistan kept rate unchanged in January policy. Extended full article body text here."},
        # Recurring valid news 2 months later — MUST be kept!
        {"url": "https://dawn.com/news/2", "headline": "SBP keeps policy rate unchanged at 12%", "published_at": "2026-03-25", "article_text": "State Bank of Pakistan kept rate unchanged in March policy."},
    ]
    kept, stats = deduplicate_articles(articles, similarity_threshold=0.88, date_window_days=3)
    assert stats["url_dups"] == 1
    assert len(kept) == 2  # Both Jan and Mar preserved!


# ---- Phase 2 Tests (#7, #9, #10, #15) ----
def test_phase2_entity_disambiguation_and_absa_formatting():
    matcher = EntityMatcher()
    # Ordinary English word "luck" or "oil" must NOT falsely match LUCK without company name / explicit ticker
    false_pos = matcher.extract_companies("Good luck to the team in today's oil painting exhibition in Lahore.")
    assert "LUCK" not in false_pos

    # Real corporate mention & multi-company asymmetric context
    text = "Lucky Cement profits fell on higher coal costs. Meanwhile, OGDC jumped 6% after a major gas discovery."
    syms = matcher.extract_companies(text)
    assert "LUCK" in syms and "OGDC" in syms
    ctxs = matcher.extract_entity_contexts(text, syms, window=0)
    assert "Lucky Cement" in ctxs["LUCK"] and "OGDC" in ctxs["OGDC"]
    formatted = format_target_sentiment_input("OGDC", ctxs["OGDC"], "Oil & Gas Development Company")
    assert formatted.startswith("[TARGET: OGDC (Oil & Gas Development Company)]")


def test_phase2_language_audit_and_iaa():
    assert detect_language("KSE-100 gained 500 points led by banking stocks.") == "en"
    assert detect_language("پاکستان اسٹاک ایکسچینج میں آج زبردست تیزی دیکھی گئی") == "ur"
    audit = audit_language_distribution(["KSE-100 gained 500 points.", "پاکستان اسٹاک ایکسچینج میں تیزی دیکھی گئی"])
    assert audit["non_english_pct"] == 50.0
    assert audit["recommend_multilingual_routing"] is True

    df_a = pd.DataFrame({"sample_id": ["1", "2", "3", "4"], "human_label": ["POSITIVE", "NEGATIVE", "NEUTRAL", "POSITIVE"], "headline": ["a", "b", "c", "d"], "target_symbol": ["HBL"] * 4})
    df_b = pd.DataFrame({"sample_id": ["1", "2", "3", "4"], "human_label": ["POSITIVE", "NEGATIVE", "NEUTRAL", "POSITIVE"]})
    iaa = evaluate_agreement(df_a, df_b)
    assert iaa["cohen_kappa"] == 1.0 and iaa["meets_quality_gate_kappa_0_75"] is True


# ---- Phase 3 Tests (#11-#14, #16) ----
def test_phase3_event_splits_class_weights_and_grouped_calibration():
    df = pd.DataFrame({
        "event_group_id": [f"g{i // 2}" for i in range(40)],
        "published_at": [f"2025-01-{(i % 28) + 1:02d}" for i in range(40)],
        "human_label": ["POSITIVE"] * 24 + ["NEGATIVE"] * 8 + ["NEUTRAL"] * 8,
    })
    tr, va, te = make_leak_free_event_splits(df)
    assert set(tr["event_group_id"]).isdisjoint(set(va["event_group_id"]))
    assert set(tr["event_group_id"]).isdisjoint(set(te["event_group_id"]))
    assert set(va["event_group_id"]).isdisjoint(set(te["event_group_id"]))

    cw = compute_class_weights([0] * 24 + [1] * 8 + [2] * 8)
    assert float(cw[1]) > float(cw[0])

    rng = np.random.default_rng(42)
    logits = rng.normal(0, 2.5, size=(60, 3))
    labels = rng.integers(0, 3, size=60)
    groups = [f"evt_{i // 3}" for i in range(60)]
    cal = fit_event_grouped_calibrator(logits, labels, groups, n_splits=5)
    assert cal["selected_temperature"] >= 0.1
    assert "oof_cal_ece" in cal


# ---- Phase 4 & 5 Tests (#17, #22-#25, #27, #28) ----
def test_phase4_whitelist_and_no_news_separation():
    valid_cols = get_whitelisted_features(["technical", "sentiment"])
    assert validate_feature_whitelist(valid_cols, ["technical", "sentiment"]) == valid_cols
    with pytest.raises(ValueError):
        validate_feature_whitelist(["ret_1d", "target_abs_dir_5d"], ["technical"])

    td = [date(2026, 1, 1) + timedelta(days=i) for i in range(25)]
    articles = pd.DataFrame([
        {"published_at": "2026-01-05T11:00:00+05:00", "timestamp_precision": "exact_datetime", "sentiment_score": 0.0, "symbols_mentioned": "HBL", "headline": "HBL holds routine AGM"},
        {"published_at": "2026-01-05T16:15:00+05:00", "timestamp_precision": "exact_datetime", "sentiment_score": 0.85, "symbols_mentioned": "OGDC", "headline": "OGDC announces major gas discovery"},
    ])
    # Post-15:00 PKT news MUST roll to next trading day (2026-01-06) (#28)
    assert align_news_to_psx_trading_date("2026-01-05T11:00:00+05:00", td) == date(2026, 1, 5)
    assert align_news_to_psx_trading_date("2026-01-05T16:15:00+05:00", td) == date(2026, 1, 6)
    assert align_news_to_psx_trading_date("2026-01-05", td, timestamp_precision="date_only") == date(2026, 1, 6)

    feat = build_rich_sentiment_features(articles, td, symbols=["HBL", "OGDC", "LUCK"])
    # HBL on 2026-01-05 has neutral 0.0 WITH has_stock_news_1d == 1; LUCK has NaN WITH has_stock_news_1d == 0 (#24)
    hbl_row = feat[(feat["symbol"] == "HBL") & (feat["trading_date"] == date(2026, 1, 5))].iloc[0]
    luck_row = feat[(feat["symbol"] == "LUCK") & (feat["trading_date"] == date(2026, 1, 5))].iloc[0]
    assert hbl_row["has_stock_news_1d"] == 1 and hbl_row["sent_decay_1d"] == 0.0
    assert luck_row["has_stock_news_1d"] == 0 and pd.isna(luck_row["sent_decay_1d"])


def test_phase5_multi_horizon_excess_targets_and_exact_purging():
    dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(120)]
    kse = {d: 100000.0 * (1.001 ** i) for i, d in enumerate(dates)}
    df = pd.DataFrame({
        "symbol": ["MEBL"] * 120,
        "trading_date": dates,
        "open": [100.0 * (1.002 ** i) for i in range(120)],
        "close": [100.0 * (1.002 ** i) for i in range(120)],
        "vol_20d": [0.015] * 120,
    })
    out = add_multi_horizon_targets(df, kse, horizons=HORIZONS, entry_mode="next_open")
    for h in HORIZONS:
        assert f"target_abs_dir_{h}d" in out.columns
        assert f"target_excess_dir_{h}d" in out.columns
        assert f"target_end_date_{h}d" in out.columns

    splits = assign_target_end_purged_splits(out, horizon=10, train_end="2024-02-20", val_end="2024-03-25")
    tr_ends = pd.to_datetime(out.loc[splits == "TRAIN", "target_end_date_10d"])
    va_starts = pd.to_datetime(out.loc[splits == "VAL", "trading_date"])
    assert tr_ends.max() < va_starts.min()
    assert (splits == "PURGE_TRAIN_VAL").sum() >= 10


# ---- Phase 6 Tests (#18, #19, #26, #29) ----
def test_phase6_metrics_leaf_sweep_and_booster_comparison():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(420, 8))
    logits = np.column_stack([X[:, 0] - X[:, 1], 0.3 * X[:, 2], -X[:, 0] + X[:, 3]])
    y = np.argmax(logits, axis=1)

    sweep = sweep_min_samples_leaf(X[:240], y[:240], X[240:330], y[240:330], leaf_values=(20, 50, 100, 200))
    assert sweep["best_min_samples_leaf"] in {20, 50, 100, 200}
    assert len(sweep["sweep_results"]) == 4

    cmp_res = compare_gradient_boosters(X[:240], y[:240], X[240:330], y[240:330], X[330:], y[330:], n_trials=2)
    assert cmp_res["models"]["hist_gb"]["available"] is True
    assert cmp_res["models"]["lightgbm"]["available"] is True
    tm = cmp_res["models"]["lightgbm"]["test_metrics"]
    for key in ("macro_f1", "balanced_accuracy", "mcc", "per_class_recall"):
        assert key in tm
