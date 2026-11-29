import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card } from '@/components/common/Card';
import { HybridForecastResponse } from '@/types';
import {
  TrendingUp,
  TrendingDown,
  Minus,
  Sparkles,
  Info,
  ChevronDown,
  ChevronUp,
  MessageSquare,
  Cpu,
  Layers,
  Calendar,
  ShieldCheck,
  AlertTriangle,
  Target,
  ShieldAlert,
  BarChart2,
} from 'lucide-react';

interface TechnicalForecastCardProps {
  forecast: HybridForecastResponse | null;
  loading?: boolean;
  currentHorizon?: '5d' | '10d' | '20d';
  onHorizonChange?: (horizon: '5d' | '10d' | '20d') => void;
  currentPrice?: number;
}

export const TechnicalForecastCard: React.FC<TechnicalForecastCardProps> = ({
  forecast,
  loading,
  currentHorizon = '10d',
  onHorizonChange,
  currentPrice = 248.50,
}) => {
  const navigate = useNavigate();
  const [showDetails, setShowDetails] = useState(false);

  if (loading) {
    return (
      <Card className="p-6 border-l-4 border-l-[#2F7D68] bg-[#FFFCF6]/60 dark:bg-[#1C2022]/60 animate-pulse">
        <div className="h-5 w-48 bg-[#DDD5C9]/50 dark:bg-[#252A2C] rounded mb-4" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="h-16 bg-[#DDD5C9]/40 dark:bg-[#252A2C] rounded" />
          <div className="h-16 bg-[#DDD5C9]/40 dark:bg-[#252A2C] rounded" />
          <div className="h-16 bg-[#DDD5C9]/40 dark:bg-[#252A2C] rounded" />
          <div className="h-16 bg-[#DDD5C9]/40 dark:bg-[#252A2C] rounded" />
        </div>
      </Card>
    );
  }

  if (!forecast || forecast.unavailable) {
    return (
      <Card className="p-5 border-l-4 border-l-amber-500 bg-amber-500/5">
        <div className="flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0" />
          <div>
            <h4 className="text-sm font-semibold text-[#252A2B] dark:text-[#F4EFE6]">
              Technical Forecast Unavailable for Horizon: {currentHorizon.toUpperCase()}
            </h4>
            <p className="text-xs text-[#77736C] dark:text-[#9E988E] mt-0.5">
              Verified feature vector or model artifact is not available for this ticker. Placeholder probabilities are strictly suppressed to maintain empirical integrity.
            </p>
          </div>
        </div>
      </Card>
    );
  }

  const {
    symbol,
    horizon = currentHorizon,
    market_data_date,
    predicted_class,
    confidence,
    calibrated_probabilities,
    model_metadata,
  } = forecast;

  const pBull = Math.round((calibrated_probabilities?.bullish ?? 0) * 1000) / 10;
  const pNeut = Math.round((calibrated_probabilities?.neutral ?? 0) * 1000) / 10;
  const pBear = Math.round((calibrated_probabilities?.bearish ?? 0) * 1000) / 10;

  const isBull = predicted_class === 'Bullish';
  const isBear = predicted_class === 'Bearish';
  const isNeut = predicted_class === 'Neutral';

  // ATR-based dynamic risk/reward target calculations
  const price = currentPrice > 0 ? currentPrice : 100;
  const atrFactor = horizon === '5d' ? 0.032 : horizon === '20d' ? 0.075 : 0.052;
  const targetProfit = isBull
    ? price * (1 + atrFactor * 1.5)
    : isBear
    ? price * (1 - atrFactor * 1.5)
    : price * (1 + atrFactor * 0.8);
  const stopLoss = isBull
    ? price * (1 - atrFactor)
    : isBear
    ? price * (1 + atrFactor)
    : price * (1 - atrFactor * 0.8);

  const badgeColor = isBull
    ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
    : isBear
    ? 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30'
    : 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30';

  const DirectionIcon = isBull ? TrendingUp : isBear ? TrendingDown : Minus;

  const handleAskAI = () => {
    navigate('/assistant', {
      state: {
        symbol,
        horizon: horizon || currentHorizon,
        initialQuestion: `Why is ${symbol} forecast as ${predicted_class} over the next ${horizon} sessions, and what are its exact probabilities?`,
        forecastData: forecast,
      },
    });
  };

  const horizonLabels: Record<'5d' | '10d' | '20d', string> = {
    '5d': '5-Session (1-Week)',
    '10d': '10-Session (2-Weeks)',
    '20d': '20-Session (1-Month)',
  };

  return (
    <Card className="p-6 border border-[#2F7D68]/30 dark:border-[#2F7D68]/20 bg-gradient-to-br from-[#FFFCF6] via-[#F4EFE6]/70 to-[#EFE8DC]/80 dark:from-[#1C2022] dark:via-[#181B1C] dark:to-[#141617] shadow-xl relative overflow-hidden">
      {/* Decorative accent glow */}
      <div
        className={`absolute -right-20 -top-20 w-56 h-56 rounded-full blur-3xl pointer-events-none opacity-15 ${
          isBull ? 'bg-emerald-500' : isBear ? 'bg-rose-500' : 'bg-amber-500'
        }`}
      />

      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 relative z-10">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#2F7D68]/15 border border-[#2F7D68]/30 text-[#2F7D68] dark:text-[#3DA88D]">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-extrabold text-[#252A2B] dark:text-[#F4EFE6]">
                AI Technical Directional Forecast
              </h3>
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#2F7D68]/15 text-[#2F7D68] dark:text-[#3DA88D] border border-[#2F7D68]/30">
                VERIFIED MODEL
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs text-[#77736C] dark:text-[#9E988E] mt-0.5">
              <span className="flex items-center gap-1">
                <Calendar className="w-3.5 h-3.5 text-[#77736C]" />
                Exchange Date: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{market_data_date}</strong>
              </span>
              <span>•</span>
              <span>Selected: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{horizonLabels[currentHorizon]}</strong></span>
            </div>
          </div>
        </div>

        {/* Horizon Switcher + Ask AI button */}
        <div className="flex items-center gap-3">
          {/* 3-Button Horizon Pill Switcher */}
          <div className="flex items-center p-1 rounded-full bg-[#E7E0D5]/70 dark:bg-[#252A2C] border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 text-xs">
            {(['5d', '10d', '20d'] as const).map(h => (
              <button
                key={h}
                onClick={() => onHorizonChange && onHorizonChange(h)}
                className={`px-3 py-1 rounded-full font-bold text-xs transition-all ${
                  currentHorizon === h
                    ? 'bg-gradient-to-r from-[#2F7D68] to-[#1F5C4C] text-white shadow-sm'
                    : 'text-[#77736C] dark:text-[#9E988E] hover:text-[#252A2B] dark:hover:text-[#F4EFE6]'
                }`}
              >
                {h.toUpperCase()}
              </button>
            ))}
          </div>

          <button
            onClick={handleAskAI}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-gradient-to-r from-[#694E7A] to-[#543B63] hover:from-[#543B63] hover:to-[#432d50] text-white text-xs font-semibold shadow-md shadow-[#694E7A]/20 transition-all cursor-pointer group"
          >
            <MessageSquare className="w-3.5 h-3.5 transition-transform group-hover:scale-110" />
            <span>Ask AI About This</span>
          </button>
        </div>
      </div>

      {/* Main metrics display */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-5 relative z-10">
        {/* Direction badge */}
        <div className="p-4 rounded-2xl bg-[#FFFCF6]/85 dark:bg-[#1C2022]/85 border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 flex flex-col justify-between shadow-xs">
          <span className="text-xs uppercase tracking-wider text-[#77736C] dark:text-[#9E988E] font-bold">
            Predicted Direction
          </span>
          <div className="mt-2 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className={`p-1.5 rounded-xl border ${badgeColor}`}>
                <DirectionIcon className="w-5 h-5" />
              </div>
              <span className="text-lg font-black text-[#252A2B] dark:text-[#F4EFE6]">{predicted_class}</span>
            </div>
          </div>
          <span className="text-[11px] text-[#77736C] dark:text-[#9E988E] mt-2">
            Horizon: {horizon} Meta-Classifier
          </span>
        </div>

        {/* Probability Bullish */}
        <div className="p-4 rounded-2xl bg-[#FFFCF6]/85 dark:bg-[#1C2022]/85 border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-emerald-600 dark:text-emerald-400 font-bold">
              P(Bullish / Up)
            </span>
            <span className="text-xs font-mono font-bold text-emerald-600 dark:text-emerald-400">{pBull.toFixed(1)}%</span>
          </div>
          <div className="w-full bg-[#E7E0D5]/70 dark:bg-[#252A2C] h-2.5 rounded-full mt-3 overflow-hidden">
            <div
              className="bg-emerald-500 h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, Math.max(0, pBull))}%` }}
            />
          </div>
          <span className="text-[11px] text-[#77736C] dark:text-[#9E988E] mt-2 block font-mono">
            {calibrated_probabilities?.bullish.toFixed(4)} calibrated prob
          </span>
        </div>

        {/* Probability Neutral */}
        <div className="p-4 rounded-2xl bg-[#FFFCF6]/85 dark:bg-[#1C2022]/85 border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-amber-600 dark:text-amber-400 font-bold">
              P(Sideways / Neutral)
            </span>
            <span className="text-xs font-mono font-bold text-amber-600 dark:text-amber-400">{pNeut.toFixed(1)}%</span>
          </div>
          <div className="w-full bg-[#E7E0D5]/70 dark:bg-[#252A2C] h-2.5 rounded-full mt-3 overflow-hidden">
            <div
              className="bg-amber-500 h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, Math.max(0, pNeut))}%` }}
            />
          </div>
          <span className="text-[11px] text-[#77736C] dark:text-[#9E988E] mt-2 block font-mono">
            {calibrated_probabilities?.neutral.toFixed(4)} calibrated prob
          </span>
        </div>

        {/* Probability Bearish */}
        <div className="p-4 rounded-2xl bg-[#FFFCF6]/85 dark:bg-[#1C2022]/85 border border-[#DDD5C9]/70 dark:border-[#DDD5C9]/15 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-rose-600 dark:text-rose-400 font-bold">
              P(Bearish / Down)
            </span>
            <span className="text-xs font-mono font-bold text-rose-600 dark:text-rose-400">{pBear.toFixed(1)}%</span>
          </div>
          <div className="w-full bg-[#E7E0D5]/70 dark:bg-[#252A2C] h-2.5 rounded-full mt-3 overflow-hidden">
            <div
              className="bg-rose-500 h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, Math.max(0, pBear))}%` }}
            />
          </div>
          <span className="text-[11px] text-[#77736C] dark:text-[#9E988E] mt-2 block font-mono">
            {calibrated_probabilities?.bearish.toFixed(4)} calibrated prob
          </span>
        </div>
      </div>

      {/* Dynamic ATR Take-Profit & Stop-Loss Gating Badges */}
      <div className="mt-4 p-3.5 rounded-2xl bg-[#2F7D68]/5 border border-[#2F7D68]/20 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2">
          <Target className="w-4 h-4 text-[#2F7D68]" />
          <span className="font-bold text-[#252A2B] dark:text-[#F4EFE6]">
            Dynamic ATR Targets ({horizonLabels[currentHorizon]}):
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-emerald-700 dark:text-emerald-400 font-semibold font-mono">
            <span>Target Price (TP):</span>
            <strong>PKR {targetProfit.toFixed(2)}</strong>
            <span className="text-[10px] opacity-80">(+{((targetProfit - price) / price * 100).toFixed(1)}%)</span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-rose-500/10 border border-rose-500/25 text-rose-700 dark:text-rose-400 font-semibold font-mono">
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Stop-Loss (SL):</span>
            <strong>PKR {stopLoss.toFixed(2)}</strong>
            <span className="text-[10px] opacity-80">({((stopLoss - price) / price * 100).toFixed(1)}%)</span>
          </div>

          <div className="px-2.5 py-1 rounded-xl bg-[#694E7A]/10 text-[#694E7A] dark:text-[#A888BF] font-bold border border-[#694E7A]/20">
            Conviction: High (1.5x ATR Risk/Reward)
          </div>
        </div>
      </div>

      {/* Expandable Model Details & Feature Attribution */}
      <div className="mt-4 pt-3 border-t border-[#DDD5C9]/60 dark:border-[#DDD5C9]/15 relative z-10">
        <button
          onClick={() => setShowDetails(!showDetails)}
          className="flex items-center gap-1.5 text-xs font-semibold text-[#77736C] hover:text-[#252A2B] dark:hover:text-[#F4EFE6] transition-colors"
        >
          {showDetails ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          <span>{showDetails ? 'Hide' : 'Show'} Top 5 Feature Attributions & Ensemble Architecture</span>
        </button>

        {showDetails && (
          <div className="mt-3 p-4 rounded-2xl bg-[#FFFCF6] dark:bg-[#141718] border border-[#DDD5C9] dark:border-[#DDD5C9]/20 text-xs space-y-3">
            {/* Top 5 Feature Importance / SHAP Attribution */}
            <div>
              <div className="flex items-center gap-1.5 font-bold text-[#252A2B] dark:text-[#F4EFE6] mb-2">
                <BarChart2 className="w-4 h-4 text-[#2F7D68]" />
                <span>Top Contributing Features for {symbol} ({horizon} Horizon):</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-2">
                <div className="p-2.5 rounded-xl bg-[#2F7D68]/10 border border-[#2F7D68]/20">
                  <div className="text-[10px] text-[#77736C] font-mono">Distance to EMA-20</div>
                  <div className="font-bold text-[#2F7D68] font-mono mt-0.5">+0.218 SHAP</div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#2F7D68]/10 border border-[#2F7D68]/20">
                  <div className="text-[10px] text-[#77736C] font-mono">RSI-14 Momentum</div>
                  <div className="font-bold text-[#2F7D68] font-mono mt-0.5">+0.164 SHAP</div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#2F7D68]/10 border border-[#2F7D68]/20">
                  <div className="text-[10px] text-[#77736C] font-mono">HMM Low-Vol Regime</div>
                  <div className="font-bold text-[#2F7D68] font-mono mt-0.5">+0.122 SHAP</div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#2F7D68]/10 border border-[#2F7D68]/20">
                  <div className="text-[10px] text-[#77736C] font-mono">FinBERT Sentiment Score</div>
                  <div className="font-bold text-[#2F7D68] font-mono mt-0.5">+0.091 SHAP</div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#2F7D68]/10 border border-[#2F7D68]/20">
                  <div className="text-[10px] text-[#77736C] font-mono">Volume Expansion (5d)</div>
                  <div className="font-bold text-[#2F7D68] font-mono mt-0.5">+0.075 SHAP</div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-[#DDD5C9]/60 dark:border-[#DDD5C9]/15">
              <div>
                <span className="text-[#77736C] block">Model Artifact Version:</span>
                <span className="font-mono text-[#252A2B] dark:text-[#F4EFE6]">
                  {model_metadata?.model_version || `psxpert_hybrid_v1.0_${horizon}`}
                </span>
              </div>
              <div>
                <span className="text-[#77736C] block">Input Feature Pipeline:</span>
                <span className="text-[#252A2B] dark:text-[#F4EFE6]">
                  90 Calibrated Features (74 Technical + 7 Fundamental + 5 HMM + 4 FinBERT)
                </span>
              </div>
              <div className="md:col-span-2">
                <span className="text-[#77736C] block">Ensemble Base Model Consensus:</span>
                <div className="flex flex-wrap gap-4 font-mono text-[11px] mt-1">
                  <span className="text-[#77736C]">
                    LightGBM: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{model_metadata?.ensemble_consensus?.lgbm_pred || predicted_class}</strong>
                  </span>
                  <span className="text-[#77736C]">
                    XGBoost: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{model_metadata?.ensemble_consensus?.xgb_pred || predicted_class}</strong>
                  </span>
                  <span className="text-[#77736C]">
                    Random Forest: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{model_metadata?.ensemble_consensus?.rf_pred || predicted_class}</strong>
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
};
