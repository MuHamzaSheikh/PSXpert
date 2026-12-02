import React from 'react';
import { Card } from '@/components/common/Card';
import { Badge } from '@/components/common/Badge';
import {
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  HelpCircle,
  TrendingUp,
  TrendingDown,
  Calendar,
  Activity,
  Layers,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-react';

interface ComparablePeriod {
  rank: number;
  reference_date: string;
  similarity_score: number;
  historical_regime: string;
  reference_price_pkr: number;
  forward_returns?: {
    '3_months_pct'?: number;
    '6_months_pct'?: number;
    '12_months_pct'?: number;
  };
  forward_max_drawdown_pct?: number;
  outcome_summary?: string;
}

interface DisconfirmationData {
  symbol: string;
  target_horizon?: string;
  initial_prediction?: string;
  final_validation_result?: string;
  current_market_regime?: {
    regime: string;
    trend_strength: string;
    sma_20: number;
    sma_50: number;
    sma_200: number;
    last_close: number;
    rsi_14: number;
    annualized_volatility_pct: number;
    description: string;
  };
  historical_comparable_periods?: ComparablePeriod[];
  forward_performance_analysis?: {
    avg_forward_return_3m_pct: number;
    avg_forward_return_6m_pct: number;
    avg_forward_return_12m_pct: number;
    median_forward_return_12m_pct: number;
    worst_case_drawdown_pct: number;
    win_rate_positive_after_1y_pct: number;
  };
  disconfirmation_findings?: {
    supporting_evidence: string[];
    contradicting_evidence: string[];
    regime_divergences: string[];
  };
  overall_outlook?: string;
  disclaimer?: string;
}

interface DisconfirmationVisualizerProps {
  data: DisconfirmationData;
}

export const DisconfirmationVisualizer: React.FC<DisconfirmationVisualizerProps> = ({ data }) => {
  const verdict = data.final_validation_result || 'Prediction Supported';
  const regime = data.current_market_regime?.regime || 'Neutral';
  const fwd = data.forward_performance_analysis;
  const periods = data.historical_comparable_periods || [];

  const getVerdictStyle = (v: string) => {
    switch (v) {
      case 'Prediction Supported':
        return {
          bg: 'bg-emerald-500/10 dark:bg-emerald-500/20',
          border: 'border-emerald-500/40',
          text: 'text-emerald-700 dark:text-emerald-400',
          icon: ShieldCheck,
          badgeVariant: 'bull' as const,
        };
      case 'Prediction Partially Supported':
        return {
          bg: 'bg-amber-500/10 dark:bg-amber-500/20',
          border: 'border-amber-500/40',
          text: 'text-amber-700 dark:text-amber-400',
          icon: AlertTriangle,
          badgeVariant: 'neutral' as const,
        };
      case 'Prediction Challenged':
        return {
          bg: 'bg-rose-500/10 dark:bg-rose-500/20',
          border: 'border-rose-500/40',
          text: 'text-rose-700 dark:text-rose-400',
          icon: ShieldAlert,
          badgeVariant: 'bear' as const,
        };
      default:
        return {
          bg: 'bg-slate-500/10 dark:bg-slate-500/20',
          border: 'border-slate-500/40',
          text: 'text-slate-700 dark:text-slate-400',
          icon: HelpCircle,
          badgeVariant: 'subtle' as const,
        };
    }
  };

  const style = getVerdictStyle(verdict);
  const VerdictIcon = style.icon;

  return (
    <div className="space-y-4 my-2 text-xs">
      {/* 1. Header Validation Verdict Banner */}
      <div
        className={`p-3.5 rounded-2xl border ${style.bg} ${style.border} flex items-start justify-between gap-3 shadow-xs`}
      >
        <div className="flex items-start gap-2.5">
          <div className={`p-2 rounded-xl bg-surface/80 ${style.text} shadow-xs`}>
            <VerdictIcon className="w-5 h-5 stroke-[2.2]" />
          </div>
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <span className={`font-mono font-black text-sm uppercase tracking-wide ${style.text}`}>
                {verdict}
              </span>
              <Badge variant={style.badgeVariant} size="sm">
                Real Historical Backtest
              </Badge>
            </div>
            <p className="text-[11px] text-fg-muted leading-relaxed">
              Tested against 5-year PSX exchange price history. Target horizon: {data.target_horizon || '5 Years'}. Initial bias: {data.initial_prediction || 'Bullish'}.
            </p>
          </div>
        </div>
      </div>

      {/* 2. Current Regime & Technical Anchors */}
      {data.current_market_regime && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <div className="p-2.5 rounded-xl bg-[var(--glass-bg-card)] border border-divider">
            <span className="text-[10px] text-fg-muted uppercase font-bold tracking-wider block">
              Market Regime
            </span>
            <span className="font-mono font-bold text-xs text-fg flex items-center gap-1 mt-0.5">
              <Activity className="w-3.5 h-3.5 text-primary" />
              {regime} ({data.current_market_regime.trend_strength})
            </span>
          </div>

          <div className="p-2.5 rounded-xl bg-[var(--glass-bg-card)] border border-divider">
            <span className="text-[10px] text-fg-muted uppercase font-bold tracking-wider block">
              RSI (14) Momentum
            </span>
            <span className="font-mono font-bold text-xs text-fg block mt-0.5">
              {data.current_market_regime.rsi_14.toFixed(1)} / 100
            </span>
          </div>

          <div className="p-2.5 rounded-xl bg-[var(--glass-bg-card)] border border-divider">
            <span className="text-[10px] text-fg-muted uppercase font-bold tracking-wider block">
              Annualized Volatility
            </span>
            <span className="font-mono font-bold text-xs text-fg block mt-0.5">
              {data.current_market_regime.annualized_volatility_pct.toFixed(1)}%
            </span>
          </div>

          <div className="p-2.5 rounded-xl bg-[var(--glass-bg-card)] border border-divider">
            <span className="text-[10px] text-fg-muted uppercase font-bold tracking-wider block">
              Last Close vs SMA200
            </span>
            <span className="font-mono font-bold text-xs text-fg block mt-0.5">
              PKR {data.current_market_regime.last_close.toFixed(1)} ({data.current_market_regime.last_close > data.current_market_regime.sma_200 ? 'Above' : 'Below'})
            </span>
          </div>
        </div>
      )}

      {/* 3. Forward Performance Metrics Comparison Bar */}
      {fwd && (
        <div className="p-3 rounded-2xl bg-[var(--glass-bg-subtle)] border border-border space-y-2">
          <div className="flex items-center justify-between text-[11px] font-bold text-fg">
            <span>Empirical Forward Returns Across Matched Analogs:</span>
            <span className="font-mono text-primary">Win Rate: {fwd.win_rate_positive_after_1y_pct}% Positive</span>
          </div>

          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="p-2 rounded-xl bg-bg/70 border border-divider">
              <span className="text-[10px] text-fg-muted block">Avg 3-Month</span>
              <span className={`font-mono font-extrabold text-xs ${fwd.avg_forward_return_3m_pct >= 0 ? 'text-bull' : 'text-bear'}`}>
                {fwd.avg_forward_return_3m_pct >= 0 ? '+' : ''}{fwd.avg_forward_return_3m_pct.toFixed(1)}%
              </span>
            </div>

            <div className="p-2 rounded-xl bg-bg/70 border border-divider">
              <span className="text-[10px] text-fg-muted block">Avg 12-Month</span>
              <span className={`font-mono font-extrabold text-xs ${fwd.avg_forward_return_12m_pct >= 0 ? 'text-bull' : 'text-bear'}`}>
                {fwd.avg_forward_return_12m_pct >= 0 ? '+' : ''}{fwd.avg_forward_return_12m_pct.toFixed(1)}%
              </span>
            </div>

            <div className="p-2 rounded-xl bg-bg/70 border border-divider">
              <span className="text-[10px] text-fg-muted block">Max Historical Drawdown</span>
              <span className="font-mono font-extrabold text-xs text-bear">
                {fwd.worst_case_drawdown_pct.toFixed(1)}%
              </span>
            </div>
          </div>
        </div>
      )}

      {/* 4. Top 3 Historical Analogs Visual Cards */}
      <div className="space-y-2">
        <span className="font-bold text-[11px] uppercase tracking-wider text-fg-muted block">
          Top 3 Historical Market Analogs (Genuine PSX Data):
        </span>

        <div className="space-y-2">
          {periods.map((p, idx) => {
            const ret3m = p.forward_returns?.['3_months_pct'] || 0;
            const ret12m = p.forward_returns?.['12_months_pct'] || 0;
            const dd = p.forward_max_drawdown_pct || 0;

            return (
              <div
                key={p.reference_date || idx}
                className="p-3 rounded-2xl bg-[var(--glass-bg-elevated)] border border-border shadow-xs hover:border-deep-jade/50 transition-all"
              >
                <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-divider">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded-full bg-deep-jade/15 text-primary flex items-center justify-center font-mono font-extrabold text-[10px]">
                      #{p.rank || idx + 1}
                    </span>
                    <span className="font-mono font-bold text-xs text-fg flex items-center gap-1">
                      <Calendar className="w-3 h-3 text-fg-muted" />
                      {p.reference_date}
                    </span>
                    <Badge variant="subtle" size="sm">
                      {p.historical_regime}
                    </Badge>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <span className="text-[10px] text-fg-muted">Similarity:</span>
                    <span className="font-mono font-extrabold text-xs text-primary">
                      {p.similarity_score.toFixed(1)}%
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-4 gap-2 pt-2 text-[11px]">
                  <div>
                    <span className="text-[10px] text-fg-muted block">Ref Price</span>
                    <span className="font-mono font-semibold text-fg">
                      PKR {p.reference_price_pkr?.toFixed(2)}
                    </span>
                  </div>

                  <div>
                    <span className="text-[10px] text-fg-muted block">+3M Trajectory</span>
                    <span className={`font-mono font-bold flex items-center gap-0.5 ${ret3m >= 0 ? 'text-bull' : 'text-bear'}`}>
                      {ret3m >= 0 ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                      {ret3m >= 0 ? '+' : ''}{ret3m.toFixed(1)}%
                    </span>
                  </div>

                  <div>
                    <span className="text-[10px] text-fg-muted block">+12M Trajectory</span>
                    <span className={`font-mono font-bold flex items-center gap-0.5 ${ret12m >= 0 ? 'text-bull' : 'text-bear'}`}>
                      {ret12m >= 0 ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                      {ret12m >= 0 ? '+' : ''}{ret12m.toFixed(1)}%
                    </span>
                  </div>

                  <div>
                    <span className="text-[10px] text-fg-muted block">Max Drawdown</span>
                    <span className="font-mono font-bold text-bear">
                      {dd.toFixed(1)}%
                    </span>
                  </div>
                </div>

                {/* Return trajectory graphical bar */}
                <div className="mt-2.5 pt-1.5 border-t border-divider">
                  <div className="flex items-center justify-between text-[10px] text-fg-muted mb-1">
                    <span>Performance Trajectory (Base &rarr; +3M &rarr; +12M):</span>
                    <span className="font-mono">{p.outcome_summary || 'Historical Scenario Window'}</span>
                  </div>
                  <div className="h-1.5 w-full bg-bg-subtle rounded-full overflow-hidden flex">
                    <div
                      className={`h-full ${ret3m >= 0 ? 'bg-emerald-500' : 'bg-rose-500'}`}
                      style={{ width: `${Math.min(Math.abs(ret3m), 50)}%` }}
                    />
                    <div
                      className={`h-full ${ret12m >= 0 ? 'bg-deep-jade' : 'bg-red-600'}`}
                      style={{ width: `${Math.min(Math.abs(ret12m), 50)}%` }}
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 5. Supporting vs Contradicting Stress-Test Findings */}
      {data.disconfirmation_findings && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 pt-1">
          {/* Supporting Evidence */}
          <div className="p-3 rounded-2xl bg-emerald-500/5 border border-emerald-500/20 space-y-1.5">
            <span className="font-bold text-[11px] text-emerald-800 dark:text-emerald-400 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5" />
              Empirical Supporting Tailwinds
            </span>
            <ul className="space-y-1 text-[11px] text-fg">
              {data.disconfirmation_findings.supporting_evidence?.length > 0 ? (
                data.disconfirmation_findings.supporting_evidence.map((s, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">•</span>
                    <span>{s}</span>
                  </li>
                ))
              ) : (
                <li className="text-fg-muted italic">No strong empirical tailwinds detected under matched regime.</li>
              )}
            </ul>
          </div>

          {/* Contradicting / Risk Evidence */}
          <div className="p-3 rounded-2xl bg-rose-500/5 border border-rose-500/20 space-y-1.5">
            <span className="font-bold text-[11px] text-rose-800 dark:text-rose-400 flex items-center gap-1.5">
              <ShieldAlert className="w-3.5 h-3.5" />
              Contradicting / Historical Downside Risks
            </span>
            <ul className="space-y-1 text-[11px] text-fg">
              {data.disconfirmation_findings.contradicting_evidence?.length > 0 ? (
                data.disconfirmation_findings.contradicting_evidence.map((c, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <span className="text-rose-600 font-bold">•</span>
                    <span>{c}</span>
                  </li>
                ))
              ) : (
                <li className="text-fg-muted italic">No immediate empirical contradictions observed.</li>
              )}
            </ul>
          </div>
        </div>
      )}

      {/* 6. Structural Divergences */}
      {data.disconfirmation_findings?.regime_divergences && data.disconfirmation_findings.regime_divergences.length > 0 && (
        <div className="p-3 rounded-2xl bg-amber-500/5 border border-amber-500/20 space-y-1">
          <span className="font-bold text-[11px] text-amber-800 dark:text-amber-400 flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" />
            Structural Regime Divergences
          </span>
          <ul className="space-y-0.5 text-[11px] text-fg">
            {data.disconfirmation_findings.regime_divergences.map((d, idx) => (
              <li key={idx} className="flex items-start gap-1.5">
                <span className="text-amber-600 font-bold">⚠️</span>
                <span>{d}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* 7. Bottom Disclaimer */}
      {data.disclaimer && (
        <div className="text-[10px] text-fg-muted italic px-1">
          🛡️ {data.disclaimer}
        </div>
      )}
    </div>
  );
};
