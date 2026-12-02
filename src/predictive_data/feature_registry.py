"""
Explicit Versioned Feature Whitelist & Availability Registry (Issue #22).
Eliminates fragile automatic numerical column selection by explicitly declaring
every permitted feature, its domain, causal availability lag, and missing-value policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    domain: str  # "technical" | "fundamental" | "sentiment" | "macro"
    availability_lag: str
    missing_strategy: str  # "native_nan" | "zero_count" | "binary_flag"
    description: str


FEATURE_REGISTRY: Dict[str, FeatureSpec] = {
    # --- Technical & Price/Volume Features (Available at close of session t) ---
    "ret_1d": FeatureSpec("ret_1d", "technical", "close_t", "native_nan", "1-session log return"),
    "ret_3d": FeatureSpec("ret_3d", "technical", "close_t", "native_nan", "3-session log return"),
    "ret_5d": FeatureSpec("ret_5d", "technical", "close_t", "native_nan", "5-session log return"),
    "ret_10d": FeatureSpec("ret_10d", "technical", "close_t", "native_nan", "10-session log return"),
    "ret_20d": FeatureSpec("ret_20d", "technical", "close_t", "native_nan", "20-session log return"),
    "ret_60d": FeatureSpec("ret_60d", "technical", "close_t", "native_nan", "60-session log return"),
    "vol_5d": FeatureSpec("vol_5d", "technical", "close_t", "native_nan", "5-session realized volatility"),
    "vol_20d": FeatureSpec("vol_20d", "technical", "close_t", "native_nan", "20-session annualized realized volatility"),
    "vol_ratio_5_20": FeatureSpec("vol_ratio_5_20", "technical", "close_t", "native_nan", "Short-to-medium volatility ratio"),
    "sma_10_50_ratio": FeatureSpec("sma_10_50_ratio", "technical", "close_t", "native_nan", "SMA10 / SMA50 trend ratio"),
    "sma_50_200_ratio": FeatureSpec("sma_50_200_ratio", "technical", "close_t", "native_nan", "SMA50 / SMA200 trend ratio"),
    "rsi_14": FeatureSpec("rsi_14", "technical", "close_t", "native_nan", "Wilder 14-session RSI"),
    "volume_surge_20d": FeatureSpec("volume_surge_20d", "technical", "close_t", "native_nan", "Volume vs trailing 20d mean"),
    "dist_to_high_252d": FeatureSpec("dist_to_high_252d", "technical", "close_t", "native_nan", "Distance to trailing 252d high"),
    "kse100_rel_ret_5d": FeatureSpec("kse100_rel_ret_5d", "technical", "close_t", "native_nan", "5d return minus KSE-100 5d return"),
    "kse100_rel_ret_20d": FeatureSpec("kse100_rel_ret_20d", "technical", "close_t", "native_nan", "20d return minus KSE-100 20d return"),

    # --- Point-in-Time Fundamental Features (Available strictly after publication_date) ---
    "has_fundamental_data": FeatureSpec("has_fundamental_data", "fundamental", "pub_date_lag", "binary_flag", "1 if PIT financial statement exists on date t"),
    "fund_eps": FeatureSpec("fund_eps", "fundamental", "pub_date_lag", "native_nan", "PIT basic EPS (PKR)"),
    "fund_roe": FeatureSpec("fund_roe", "fundamental", "pub_date_lag", "native_nan", "PIT Return on Equity"),
    "fund_net_margin": FeatureSpec("fund_net_margin", "fundamental", "pub_date_lag", "native_nan", "PIT Net Profit Margin"),
    "fund_de_ratio": FeatureSpec("fund_de_ratio", "fundamental", "pub_date_lag", "native_nan", "PIT Debt-to-Equity ratio"),
    "fund_fcf_margin": FeatureSpec("fund_fcf_margin", "fundamental", "pub_date_lag", "native_nan", "PIT Free Cash Flow Margin"),
    "fund_pe_pit": FeatureSpec("fund_pe_pit", "fundamental", "close_t_and_pub_date", "native_nan", "PIT Price-to-Earnings ratio"),
    "fund_pb_pit": FeatureSpec("fund_pb_pit", "fundamental", "close_t_and_pub_date", "native_nan", "PIT Price-to-Book ratio"),
    "fund_days_since_filing": FeatureSpec("fund_days_since_filing", "fundamental", "pub_date_lag", "native_nan", "Staleness in days since latest filing"),

    # --- Sentiment, Recency, Intensity, Volume & Availability Features (PSX 15:00 PKT cutoff) ---
    "has_stock_news_1d": FeatureSpec("has_stock_news_1d", "sentiment", "pkt_1500_cutoff", "binary_flag", "Explicit 1d stock news presence flag (#24)"),
    "has_stock_news_7d": FeatureSpec("has_stock_news_7d", "sentiment", "pkt_1500_cutoff", "binary_flag", "Explicit 7d stock news presence flag (#24)"),
    "stock_news_count_1d": FeatureSpec("stock_news_count_1d", "sentiment", "pkt_1500_cutoff", "zero_count", "1d article count for stock"),
    "stock_news_count_7d": FeatureSpec("stock_news_count_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "7d article count for stock"),
    "days_since_last_stock_news": FeatureSpec("days_since_last_stock_news", "sentiment", "pkt_1500_cutoff", "native_nan", "Trading days since most recent stock article"),
    "sent_decay_1d": FeatureSpec("sent_decay_1d", "sentiment", "pkt_1500_cutoff", "native_nan", "Recency-decayed sentiment (half-life 1d, NaN if no news)"),
    "sent_decay_3d": FeatureSpec("sent_decay_3d", "sentiment", "pkt_1500_cutoff", "native_nan", "Recency-decayed sentiment (half-life 3d, NaN if no news)"),
    "sent_decay_7d": FeatureSpec("sent_decay_7d", "sentiment", "pkt_1500_cutoff", "native_nan", "Recency-decayed sentiment (half-life 7d, NaN if no news)"),
    "sent_intensity_7d": FeatureSpec("sent_intensity_7d", "sentiment", "pkt_1500_cutoff", "native_nan", "Mean |sentiment_score| over trailing 7d"),
    "sent_max_abs_7d": FeatureSpec("sent_max_abs_7d", "sentiment", "pkt_1500_cutoff", "native_nan", "Peak absolute sentiment shock over trailing 7d"),
    "sent_dispersion_7d": FeatureSpec("sent_dispersion_7d", "sentiment", "pkt_1500_cutoff", "native_nan", "Std dev of article sentiment over trailing 7d"),
    "sent_momentum_3_14d": FeatureSpec("sent_momentum_3_14d", "sentiment", "pkt_1500_cutoff", "native_nan", "Sentiment shift: 3d decay minus 14d decay"),
    "news_volume_zscore_30d": FeatureSpec("news_volume_zscore_30d", "sentiment", "pkt_1500_cutoff", "native_nan", "Abnormal news volume z-score vs trailing 30d"),
    "evt_earnings_dividend_7d": FeatureSpec("evt_earnings_dividend_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "Earnings/dividend event count in trailing 7d"),
    "evt_macro_sbp_imf_7d": FeatureSpec("evt_macro_sbp_imf_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "Macro/SBP/IMF event count in trailing 7d"),
    "evt_discovery_contract_7d": FeatureSpec("evt_discovery_contract_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "Discovery/contract/expansion event count in trailing 7d"),
    "evt_regulatory_risk_7d": FeatureSpec("evt_regulatory_risk_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "Regulatory/tariff/litigation risk event count in trailing 7d"),
    "has_mkt_news_1d": FeatureSpec("has_mkt_news_1d", "sentiment", "pkt_1500_cutoff", "binary_flag", "Explicit 1d market-wide news presence flag"),
    "mkt_news_count_7d": FeatureSpec("mkt_news_count_7d", "sentiment", "pkt_1500_cutoff", "zero_count", "Trailing 7d market-wide news volume"),
    "mkt_sent_decay_7d": FeatureSpec("mkt_sent_decay_7d", "sentiment", "pkt_1500_cutoff", "native_nan", "Recency-decayed market sentiment (NaN if no news)"),
}


def get_whitelisted_features(domains: Sequence[str]) -> List[str]:
    """Returns explicitly whitelisted feature names for the requested domains in deterministic order."""
    dom_set = set(domains)
    return [name for name, spec in FEATURE_REGISTRY.items() if spec.domain in dom_set]


def validate_feature_whitelist(columns: Sequence[str], allowed_domains: Sequence[str]) -> List[str]:
    """Asserts every requested feature column is explicitly registered in FEATURE_REGISTRY (#22)."""
    allowed = set(get_whitelisted_features(allowed_domains))
    illegal = [c for c in columns if c not in allowed]
    if illegal:
        raise ValueError(f"Unregistered or disallowed feature columns blocked by whitelist: {illegal}")
    return list(columns)
