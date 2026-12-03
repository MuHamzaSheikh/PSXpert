import React from 'react';
import { Card } from '@/components/common/Card';
import { Activity } from 'lucide-react';
import { cn } from '@/utils/cn';
import { THEME_COLOR_FALLBACKS } from '@/theme/tokens';

interface FearGreedGaugeProps {
  score?: number; // 0 to 100
  history?: { label: string; score: number }[];
  explanation?: string;
  updatedLabel?: string;
  compact?: boolean;
  className?: string;
}

// Gauge geometry (SVG user units). Everything lives inside the viewBox with margin to spare:
//   arc stroke extents  x: 22..218, y: 22..(CY + cap)   |   viewBox 240 x 150
const VB_W = 240;
const VB_H = 150;
const CX = 120;
const CY = 118;
const R = 90;
const STROKE = 16;
const ARC_START_X = CX - R;
const ARC_END_X = CX + R;
const ARC_PATH = `M ${ARC_START_X} ${CY} A ${R} ${R} 0 0 1 ${ARC_END_X} ${CY}`;
const NEEDLE_LEN = R - STROKE / 2 - 6;

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));

function describeScore(score: number) {
  if (score < 25) return { label: 'EXTREME FEAR', badge: 'text-rose-500 bg-rose-500/10 border-rose-500/25' };
  if (score < 45) return { label: 'FEAR', badge: 'text-orange-500 bg-orange-500/10 border-orange-500/25' };
  if (score <= 55) return { label: 'NEUTRAL', badge: 'text-amber-500 bg-amber-500/10 border-amber-500/25' };
  if (score <= 75) return { label: 'GREED', badge: 'text-emerald-500 bg-emerald-500/10 border-emerald-500/25' };
  return { label: 'EXTREME GREED', badge: 'text-brand-500 bg-brand-500/10 border-brand-500/25' };
}

export const FearGreedGauge: React.FC<FearGreedGaugeProps> = ({
  score = 49,
  history = [
    { label: 'Previous Close', score: 56.5 },
    { label: '1 Week Ago', score: 61.0 },
    { label: '1 Month Ago', score: 61.1 },
    { label: '1 Year Ago', score: 29.7 },
  ],
  explanation = 'Computed from Market Breadth, Momentum, Volatility & Sector Participation',
  updatedLabel = 'Updated EOD',
  compact = false,
  className,
}) => {
  const safeScore = clamp(score, 0, 100);
  const { label, badge } = describeScore(safeScore);

  // Score 0 -> -90deg, 50 -> 0deg, 100 -> +90deg (needle is drawn pointing straight up)
  const needleAngle = -90 + (safeScore / 100) * 180;

  return (
    // `@container` makes the card its own size container: the gauge/history layout reacts to the
    // width actually available to this card (it sits in a 1/3 column on desktop) instead of the
    // viewport width, which is what previously forced a 2-column layout into a ~300px card.
    <Card className={cn('@container p-4 sm:p-5 flex flex-col gap-4 min-w-0', className)}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-border pb-3">
        <div className="flex items-center gap-2 min-w-0">
          <Activity className="w-4 h-4 shrink-0 text-brand-600 dark:text-brand-400" />
          <span className="font-semibold text-sm text-fg">PSX Market Sentiment</span>
        </div>
        <span className="text-[11px] font-semibold text-fg-subtle uppercase tracking-wider whitespace-nowrap">
          Fear &amp; Greed Index
        </span>
      </div>

      <div className={cn('grid grid-cols-1 gap-5 items-center min-w-0', !compact && '@lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] @lg:gap-6')}>
        {/* Left: semicircle gauge */}
        <div className="flex flex-col items-center min-w-0">
          <svg
            viewBox={`0 0 ${VB_W} ${VB_H}`}
            className="block w-full max-w-[17rem] h-auto"
            role="img"
            aria-label={`PSX market sentiment ${Math.round(safeScore)} out of 100, ${label.toLowerCase()}`}
          >
            <defs>
              {/* userSpaceOnUse: colours are tied to position along the arc, not to the dash window */}
              <linearGradient id="fgGaugeGradient" gradientUnits="userSpaceOnUse" x1={ARC_START_X} y1="0" x2={ARC_END_X} y2="0">
                <stop offset="0%" stopColor={THEME_COLOR_FALLBACKS.gauge[0]} />
                <stop offset="25%" stopColor={THEME_COLOR_FALLBACKS.gauge[1]} />
                <stop offset="50%" stopColor={THEME_COLOR_FALLBACKS.gauge[2]} />
                <stop offset="75%" stopColor={THEME_COLOR_FALLBACKS.gauge[3]} />
                <stop offset="100%" stopColor={THEME_COLOR_FALLBACKS.gauge[4]} />
              </linearGradient>
            </defs>

            {/* Track: full range, softened so the active portion reads clearly */}
            <path d={ARC_PATH} fill="none" stroke="url(#fgGaugeGradient)" strokeWidth={STROKE} strokeLinecap="round" opacity="0.28" />

            {/* Active arc: from 0 up to the current score */}
            <path
              d={ARC_PATH}
              pathLength={100}
              fill="none"
              stroke="url(#fgGaugeGradient)"
              strokeWidth={STROKE}
              strokeLinecap="round"
              strokeDasharray={`${safeScore} 100`}
              style={{ transition: 'stroke-dasharray 600ms cubic-bezier(0.22, 1, 0.36, 1)' }}
            />

            {/* Scale end labels */}
            <text x={ARC_START_X} y={CY + 24} textAnchor="middle" fontSize="10" fontWeight="600" style={{ fill: 'var(--theme-fg-subtle)' }}>
              0
            </text>
            <text x={ARC_END_X} y={CY + 24} textAnchor="middle" fontSize="10" fontWeight="600" style={{ fill: 'var(--theme-fg-subtle)' }}>
              100
            </text>

            {/* Needle (tapered) */}
            <g
              style={{
                transform: `rotate(${needleAngle}deg)`,
                transformOrigin: `${CX}px ${CY}px`,
                transition: 'transform 600ms cubic-bezier(0.22, 1, 0.36, 1)',
              }}
            >
              <path d={`M ${CX - 4} ${CY} L ${CX} ${CY - NEEDLE_LEN} L ${CX + 4} ${CY} Z`} style={{ fill: 'var(--theme-fg)' }} />
            </g>

            {/* Pivot hub */}
            <circle cx={CX} cy={CY} r="9" style={{ fill: 'var(--theme-fg)' }} />
            <circle cx={CX} cy={CY} r="3.5" style={{ fill: 'var(--color-surface)' }} />
          </svg>

          {/* Score & label, centred on the same axis as the needle pivot */}
          <div className="flex flex-col items-center gap-1.5 -mt-1">
            <div className="text-3xl leading-none font-extrabold font-mono tabular-nums text-fg">{Math.round(safeScore)}</div>
            <div className={cn('inline-flex items-center justify-center px-2.5 py-0.5 rounded-full text-xs font-bold border whitespace-nowrap', badge)}>
              {label}
            </div>
          </div>
        </div>

        {/* Right: historical comparison */}
        {!compact && (
          <div className="min-w-0 border-t @lg:border-t-0 @lg:border-l border-border pt-3 @lg:pt-0 @lg:pl-5">
            <div className="text-xs font-medium text-fg-subtle mb-1.5">Historical Comparison</div>
            <div className="divide-y divide-border/40">
              {history.map(item => {
                let itemColor = 'text-amber-500';
                if (item.score < 45) itemColor = 'text-rose-500';
                else if (item.score > 55) itemColor = 'text-emerald-500';

                return (
                  <div key={item.label} className="flex items-center justify-between gap-3 text-xs py-1.5">
                    <span className="text-fg-muted whitespace-nowrap">{item.label}</span>
                    <div className="flex items-baseline gap-2 shrink-0">
                      <span className={cn('font-mono font-bold tabular-nums', itemColor)}>{item.score.toFixed(1)}</span>
                      <span className="text-[10px] text-fg-subtle w-10 text-right">
                        {item.score < 45 ? 'Fear' : item.score > 55 ? 'Greed' : 'Neutral'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>

      <div className="pt-3 border-t border-border flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px] text-fg-subtle">
        <span className="min-w-0">{explanation}</span>
        <span className="font-mono whitespace-nowrap">{updatedLabel}</span>
      </div>
    </Card>
  );
};
