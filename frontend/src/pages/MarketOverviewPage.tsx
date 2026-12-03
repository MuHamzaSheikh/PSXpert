import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card } from '@/components/common/Card';
import { Badge } from '@/components/common/Badge';
import { Button } from '@/components/common/Button';
import { PageHeader } from '@/components/common/PageHeader';
import { TradingViewChart } from '@/components/charts/TradingViewChart';
import { FearGreedGauge } from '@/components/charts/FearGreedGauge';
import { api } from '@/api/client';
import { MarketOverviewPayload, MarketStockItem, OHLCVResponse, SectorMetric } from '@/types';
import { THEME_COLOR_FALLBACKS } from '@/theme/tokens';
import {
  Activity,
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Bot,
  Compass,
  Flame,
  Layers,
  LineChart,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  X,
} from 'lucide-react';

type MoverSortKey = 'pct_change' | 'point_change' | 'close' | 'volume';

function formatCompactNumber(val: number): string {
  if (val >= 1e9) return `${(val / 1e9).toFixed(2)}B`;
  if (val >= 1e6) return `${(val / 1e6).toFixed(2)}M`;
  if (val >= 1e3) return `${(val / 1e3).toFixed(1)}K`;
  return val.toLocaleString();
}

export const MarketOverviewPage: React.FC = () => {
  const navigate = useNavigate();

  const [overview, setOverview] = useState<MarketOverviewPayload | null>(null);
  const [ohlcv, setOhlcv] = useState<OHLCVResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartLoading, setChartLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [isMock, setIsMock] = useState(false);

  const [timeframe, setTimeframe] = useState<string>('1Y');
  const [showAllSectors, setShowAllSectors] = useState(false);
  const [selectedSector, setSelectedSector] = useState<SectorMetric | null>(null);

  const [moverTab, setMoverTab] = useState<'gainers' | 'losers'>('gainers');
  const [moverSort, setMoverSort] = useState<MoverSortKey>('pct_change');
  const [activeMetricMode, setActiveMetricMode] = useState<'volume' | 'turnover'>('volume');

  const daysNeededForTimeframe = (tf: string): number => {
    switch (tf) {
      case '1D':
      case '1W':
        return 30;
      case '1M':
        return 45;
      case '3M':
        return 90;
      case '6M':
        return 180;
      case '1Y':
        return 270;
      case '5Y':
        return 1300;
      case 'ALL':
      default:
        return 10000;
    }
  };

  const loadData = async (forceRefresh = false) => {
    if (forceRefresh) setRefreshing(true);
    else setLoading(true);

    try {
      const ovRes = await api.getMarketOverview(forceRefresh);
      setOverview(ovRes.data);
      setIsMock(ovRes.isMock);
    } catch (err) {
      console.error('Failed to load Market Overview:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadData(false);
  }, []);

  useEffect(() => {
    const needed = daysNeededForTimeframe(timeframe);
    if (ohlcv && ohlcv.candles.length >= needed) {
      setChartLoading(false);
      return;
    }
    let cancelled = false;
    setChartLoading(true);
    api
      .getOHLCV('KSE100', needed)
      .then(res => {
        if (!cancelled) setOhlcv(res.data);
      })
      .catch(err => console.error('Failed to load KSE-100 chart:', err))
      .finally(() => {
        if (!cancelled) setChartLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [timeframe]);

  const visibleSectors = useMemo(() => {
    if (!overview?.sectors) return [];
    if (showAllSectors) return overview.sectors;
    // Show top 6 + bottom 4 when collapsed so both leaders and laggards are visible
    if (overview.sectors.length <= 10) return overview.sectors;
    const top = overview.sectors.slice(0, 6);
    const bot = overview.sectors.slice(-4);
    const seen = new Set(top.map(s => s.sector));
    return [...top, ...bot.filter(s => !seen.has(s.sector))];
  }, [overview?.sectors, showAllSectors]);

  const maxAbsSectorPct = useMemo(() => {
    if (!visibleSectors.length) return 1;
    return Math.max(1, ...visibleSectors.map(s => Math.abs(s.avg_pct_change)));
  }, [visibleSectors]);

  const sortedMovers = useMemo(() => {
    const raw: MarketStockItem[] =
      moverTab === 'gainers' ? overview?.top_gainers || [] : overview?.top_losers || [];
    const copy = [...raw];
    copy.sort((a, b) => {
      if (moverTab === 'losers' && moverSort === 'pct_change') {
        return a.pct_change - b.pct_change;
      }
      if (moverTab === 'losers' && moverSort === 'point_change') {
        return a.point_change - b.point_change;
      }
      return b[moverSort] - a[moverSort];
    });
    return copy.slice(0, 10);
  }, [overview?.top_gainers, overview?.top_losers, moverTab, moverSort]);

  const mostActiveList = useMemo(() => {
    const src =
      activeMetricMode === 'volume'
        ? overview?.most_active_volume || []
        : overview?.most_active_turnover || [];
    return src.slice(0, 10);
  }, [overview?.most_active_volume, overview?.most_active_turnover, activeMetricMode]);

  const breadth = overview?.breadth;
  const advPct = breadth?.advances_pct ?? 0;
  const decPct = breadth?.declines_pct ?? 0;
  const uncPct = breadth?.unchanged_pct ?? 0;

  // SVG Donut geometry (r=42, circumference = 263.89)
  const C = 2 * Math.PI * 42;
  const advLen = (advPct / 100) * C;
  const decLen = (decPct / 100) * C;
  const uncLen = (uncPct / 100) * C;

  const hist = overview?.historical_analytics;
  const trading = overview?.trading_activity;

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <PageHeader
        title="PSX Market Overview"
        subtitle="Comprehensive Pakistan Stock Exchange analytics, index performance, breadth, sector rotation, and liquidity intelligence."
        badge={
          <Badge variant={isMock ? 'neutral' : 'brand'} size="sm">
            {overview?.data_status || 'EOD Historical Dataset'}
            {overview?.data_timestamp ? ` • ${overview.data_timestamp}` : ''}
          </Badge>
        }
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="glass"
              size="sm"
              onClick={() => loadData(true)}
              isLoading={refreshing}
              className="gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Refresh Analytics</span>
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => navigate('/screener')}
              className="gap-1.5"
            >
              <span>Open Screener</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Button>
          </div>
        }
      />

      {loading && !overview ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[1, 2, 3].map(i => (
            <Card key={i} className="p-5 h-32 psx-loading-pulse">
              <span className="sr-only">Loading</span>
            </Card>
          ))}
        </div>
      ) : (
        <>
          {/* A. Market Indices Overview (KSE-100, KSE-30, All Share) */}
          <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {(overview?.indices || []).map(idx => {
              if (!idx.available) {
                return (
                  <Card key={idx.index_symbol} className="p-5 flex flex-col justify-between gap-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase tracking-wider text-fg-muted">
                        {idx.name} ({idx.index_symbol})
                      </span>
                      <Badge variant="subtle" size="sm">
                        Unavailable
                      </Badge>
                    </div>
                    <div className="text-sm font-semibold text-fg-muted">Dataset Not Ingested</div>
                    <p className="text-[11px] text-fg-subtle leading-relaxed">
                      {idx.unavailable_reason || `No historical feed for ${idx.index_symbol} in local DB.`}
                    </p>
                  </Card>
                );
              }

              const isUp = (idx.point_change ?? 0) >= 0;
              const pts = idx.sparkline || [];
              const minP = pts.length ? Math.min(...pts) : 0;
              const maxP = pts.length ? Math.max(...pts) : 1;
              const sparkPath =
                pts.length > 1
                  ? pts
                      .map((v, i) => {
                        const x = (i / (pts.length - 1)) * 96;
                        const y = 28 - ((v - minP) / (maxP - minP || 1)) * 24;
                        return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
                      })
                      .join(' ')
                  : '';

              return (
                <Card key={idx.index_symbol} elevated className="p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold uppercase tracking-wider text-fg-muted">
                        {idx.name}
                      </div>
                      <div className="text-[11px] text-fg-subtle font-mono">
                        Updated {idx.trading_date}
                      </div>
                    </div>
                    <Badge variant={isUp ? 'bull' : 'bear'} size="sm">
                      {isUp ? (
                        <ArrowUpRight className="w-3 h-3" />
                      ) : (
                        <ArrowDownRight className="w-3 h-3" />
                      )}
                      {isUp ? '+' : ''}
                      {(idx.pct_change ?? 0).toFixed(2)}%
                    </Badge>
                  </div>

                  <div className="flex items-end justify-between gap-3">
                    <div>
                      <div className="text-2xl sm:text-3xl font-black font-mono tabular-nums text-fg">
                        {(idx.close ?? 0).toLocaleString(undefined, {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}
                      </div>
                      <div className="flex items-center gap-3 text-xs font-mono tabular-nums mt-1">
                        <span className={isUp ? 'text-bull font-bold' : 'text-bear font-bold'}>
                          {isUp ? '+' : ''}
                          {(idx.point_change ?? 0).toFixed(2)} pts
                        </span>
                        <span className="text-fg-subtle">
                          Prev Close: {(idx.previous_close ?? 0).toLocaleString()}
                        </span>
                      </div>
                    </div>

                    {sparkPath && (
                      <svg viewBox="0 0 96 32" className="w-24 h-8 shrink-0">
                        <path
                          d={sparkPath}
                          fill="none"
                          stroke={isUp ? THEME_COLOR_FALLBACKS.bull : THEME_COLOR_FALLBACKS.bear}
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    )}
                  </div>
                </Card>
              );
            })}
          </section>

          {/* B. Interactive KSE-100 Performance Chart + C. Market Breadth Analysis */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-8 p-4 sm:p-5 space-y-3 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-divider">
                <div className="flex items-center gap-2">
                  <LineChart className="w-4 h-4 text-primary" />
                  <h2 className="font-bold text-sm text-fg">KSE-100 Historical Performance</h2>
                </div>
                <span className="text-[11px] font-mono text-fg-subtle">
                  {hist?.total_sessions ? `${hist.total_sessions.toLocaleString()} Daily Sessions` : 'Daily EOD Bars'}
                </span>
              </div>

              {chartLoading && (!ohlcv?.candles || ohlcv.candles.length === 0) ? (
                <div className="h-[380px] flex items-center justify-center text-xs text-fg-muted psx-loading-pulse">
                  Loading KSE-100 historical candlesticks...
                </div>
              ) : ohlcv?.candles && ohlcv.candles.length > 0 ? (
                <TradingViewChart
                  candles={ohlcv.candles}
                  symbol="KSE100"
                  height={380}
                  timeframe={timeframe}
                  timeframeOptions={['1D', '1W', '1M', '3M', '6M', '1Y', '5Y', 'ALL']}
                  onTimeframeChange={setTimeframe}
                  showVolume={false}
                />
              ) : (
                <div className="h-[380px] flex items-center justify-center text-xs text-fg-muted">
                  Historical KSE-100 candlestick dataset unavailable.
                </div>
              )}
            </Card>

            {/* C. Market Breadth Analysis */}
            <Card className="lg:col-span-4 p-4 sm:p-5 flex flex-col justify-between gap-4 min-w-0">
              <div className="flex items-center justify-between border-b border-divider pb-2.5">
                <div className="flex items-center gap-2">
                  <Layers className="w-4 h-4 text-primary" />
                  <h2 className="font-bold text-sm text-fg">Market Breadth</h2>
                </div>
                <span className="text-[11px] font-mono text-fg-subtle">
                  {breadth?.total || 0} Active Stocks
                </span>
              </div>

              <div className="flex items-center justify-center gap-6 py-2">
                <div className="relative w-32 h-32 shrink-0">
                  <svg viewBox="0 0 110 110" className="w-full h-full -rotate-90">
                    <circle
                      cx="55"
                      cy="55"
                      r="42"
                      fill="none"
                      stroke="var(--color-border-base)"
                      strokeWidth="12"
                      opacity="0.35"
                    />
                    {advLen > 0 && (
                      <circle
                        cx="55"
                        cy="55"
                        r="42"
                        fill="none"
                        stroke={THEME_COLOR_FALLBACKS.bull}
                        strokeWidth="12"
                        strokeDasharray={`${advLen} ${C}`}
                        strokeDashoffset={0}
                      />
                    )}
                    {decLen > 0 && (
                      <circle
                        cx="55"
                        cy="55"
                        r="42"
                        fill="none"
                        stroke={THEME_COLOR_FALLBACKS.bear}
                        strokeWidth="12"
                        strokeDasharray={`${decLen} ${C}`}
                        strokeDashoffset={-advLen}
                      />
                    )}
                    {uncLen > 0 && (
                      <circle
                        cx="55"
                        cy="55"
                        r="42"
                        fill="none"
                        stroke={THEME_COLOR_FALLBACKS.neutral}
                        strokeWidth="12"
                        strokeDasharray={`${uncLen} ${C}`}
                        strokeDashoffset={-(advLen + decLen)}
                      />
                    )}
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                    <span className="text-[10px] uppercase tracking-wider text-fg-subtle font-semibold">
                      A/D Ratio
                    </span>
                    <span className="text-xl font-black font-mono tabular-nums text-fg">
                      {breadth?.advance_decline_ratio !== null &&
                      breadth?.advance_decline_ratio !== undefined
                        ? breadth.advance_decline_ratio.toFixed(2)
                        : 'N/A'}
                    </span>
                  </div>
                </div>

                <div className="space-y-2.5 text-xs flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-fg-muted">
                      <span className="w-2.5 h-2.5 rounded-full bg-bull" />
                      Advances
                    </span>
                    <span className="font-mono font-bold tabular-nums text-bull">
                      {breadth?.advances ?? 0} ({advPct}%)
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-fg-muted">
                      <span className="w-2.5 h-2.5 rounded-full bg-bear" />
                      Declines
                    </span>
                    <span className="font-mono font-bold tabular-nums text-bear">
                      {breadth?.declines ?? 0} ({decPct}%)
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-fg-muted">
                      <span className="w-2.5 h-2.5 rounded-full bg-[var(--color-neutral-state)]" />
                      Unchanged
                    </span>
                    <span className="font-mono font-bold tabular-nums text-fg-muted">
                      {breadth?.unchanged ?? 0} ({uncPct}%)
                    </span>
                  </div>
                </div>
              </div>

              <div className="psx-subtile p-3 text-[11px] text-fg-muted leading-relaxed">
                {(breadth?.advances ?? 0) >= (breadth?.declines ?? 0)
                  ? 'Broad positive participation: advancing equities outnumber decliners.'
                  : 'Negative internal breadth: declining stocks outnumber gainers even if heavyweight index constituents hold up.'}
              </div>
            </Card>
          </section>

          {/* D. Sector Performance & E. Sector Rotation Analysis */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Sector Performance Interactive Bars */}
            <Card className="lg:col-span-7 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-primary" />
                  <h2 className="font-bold text-sm text-fg">
                    Sector Performance ({overview?.sectors.length || 0} Sectors)
                  </h2>
                </div>
                <button
                  onClick={() => setShowAllSectors(v => !v)}
                  className="text-xs font-semibold text-primary hover:underline cursor-pointer"
                >
                  {showAllSectors ? 'Show Top & Bottom 10' : 'Show All Sectors'}
                </button>
              </div>

              <p className="text-[11px] text-fg-subtle">
                Click any sector row to inspect constituent stocks, advances/declines, and turnover.
              </p>

              <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                {visibleSectors.map(sec => {
                  const isPos = sec.avg_pct_change >= 0;
                  const barWidth = Math.min(
                    100,
                    Math.max(4, (Math.abs(sec.avg_pct_change) / maxAbsSectorPct) * 100)
                  );
                  return (
                    <button
                      key={sec.sector}
                      onClick={() => setSelectedSector(sec)}
                      className="w-full text-left p-2.5 rounded-xl border border-border/70 bg-surface/60 hover:bg-surface hover:border-primary/50 transition-all cursor-pointer space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-fg truncate">{sec.sector}</span>
                        <div className="flex items-center gap-3 shrink-0 font-mono tabular-nums">
                          <span className="text-[11px] text-fg-subtle">
                            <span className="text-bull">{sec.advances}↑</span> /{' '}
                            <span className="text-bear">{sec.declines}↓</span>
                          </span>
                          <span className={`font-bold ${isPos ? 'text-bull' : 'text-bear'}`}>
                            {isPos ? '+' : ''}
                            {sec.avg_pct_change.toFixed(2)}%
                          </span>
                        </div>
                      </div>
                      <div className="w-full h-1.5 rounded-full bg-bg-elevated overflow-hidden">
                        <div
                          className={`h-full rounded-full ${isPos ? 'bg-bull' : 'bg-bear'}`}
                          style={{ width: `${barWidth}%` }}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            </Card>

            {/* E. Sector Rotation Analysis */}
            <Card className="lg:col-span-5 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex items-center justify-between border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <Compass className="w-4 h-4 text-secondary" />
                  <h2 className="font-bold text-sm text-fg">Sector Rotation Analysis</h2>
                </div>
                <Badge variant="plum" size="sm">
                  AI-Inferred Posture
                </Badge>
              </div>

              <div className="psx-subtile p-3 text-[11px] text-fg-muted leading-relaxed">
                <strong>Scope Note:</strong> Compares observed single-session sector returns against the
                all-market average ({overview?.sectors.length ? 'relative strength' : 'N/A'}). Multi-week
                institutional capital flows require multi-session sector time series.
              </div>

              <div className="overflow-x-auto">
                <table className="psx-table">
                  <thead className="psx-table-head">
                    <tr>
                      <th className="py-2 px-2">Sector</th>
                      <th className="py-2 px-2 text-right">Rel. Str.</th>
                      <th className="py-2 px-2 text-right">Posture</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(overview?.sectors || []).slice(0, 8).map(sec => {
                      const qVariant =
                        sec.rotation_quadrant === 'Leading'
                          ? 'bull'
                          : sec.rotation_quadrant === 'Lagging'
                          ? 'bear'
                          : 'neutral';
                      return (
                        <tr
                          key={sec.sector}
                          onClick={() => setSelectedSector(sec)}
                          className="psx-table-row cursor-pointer"
                        >
                          <td className="py-2 px-2 font-medium text-fg truncate max-w-[150px]">
                            {sec.sector}
                          </td>
                          <td
                            className={`py-2 px-2 text-right font-mono tabular-nums font-bold ${
                              sec.relative_strength >= 0 ? 'text-bull' : 'text-bear'
                            }`}
                          >
                            {sec.relative_strength >= 0 ? '+' : ''}
                            {sec.relative_strength.toFixed(2)}%
                          </td>
                          <td className="py-2 px-2 text-right">
                            <Badge variant={qVariant} size="sm">
                              {sec.rotation_quadrant}
                            </Badge>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          </section>

          {/* F. Top Gainers / Top Losers + G. Most Active Stocks */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* F. Top Gainers & Losers */}
            <Card className="lg:col-span-6 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
                <div className="psx-tab-track text-xs">
                  <button
                    onClick={() => setMoverTab('gainers')}
                    className={`px-3 py-1 rounded-full font-bold flex items-center gap-1 cursor-pointer ${
                      moverTab === 'gainers' ? 'bg-bull text-white' : 'text-fg-muted hover:text-fg'
                    }`}
                  >
                    <TrendingUp className="w-3.5 h-3.5" />
                    Top Gainers
                  </button>
                  <button
                    onClick={() => setMoverTab('losers')}
                    className={`px-3 py-1 rounded-full font-bold flex items-center gap-1 cursor-pointer ${
                      moverTab === 'losers' ? 'bg-bear text-white' : 'text-fg-muted hover:text-fg'
                    }`}
                  >
                    <TrendingDown className="w-3.5 h-3.5" />
                    Top Losers
                  </button>
                </div>

                <select
                  aria-label="Sort movers"
                  value={moverSort}
                  onChange={e => setMoverSort(e.target.value as MoverSortKey)}
                  className="psx-input w-auto px-2.5 py-1 text-xs"
                >
                  <option value="pct_change">Sort: % Change</option>
                  <option value="point_change">Sort: Points</option>
                  <option value="close">Sort: Price</option>
                  <option value="volume">Sort: Volume</option>
                </select>
              </div>

              <div className="overflow-x-auto">
                <table className="psx-table">
                  <thead className="psx-table-head">
                    <tr>
                      <th className="py-2 px-2">Symbol</th>
                      <th className="py-2 px-2 text-right">Price</th>
                      <th className="py-2 px-2 text-right">Chg</th>
                      <th className="py-2 px-2 text-right">% Chg</th>
                      <th className="py-2 px-2 text-right">Volume</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sortedMovers.map(item => {
                      const isPos = item.pct_change >= 0;
                      return (
                        <tr
                          key={item.symbol}
                          onClick={() => navigate(`/analysis/${item.symbol}`)}
                          className="psx-table-row cursor-pointer"
                        >
                          <td className="py-2 px-2">
                            <div className="font-mono font-bold text-fg">{item.symbol}</div>
                            <div className="text-[11px] text-fg-subtle truncate max-w-[140px]">
                              {item.company_name}
                            </div>
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-fg">
                            {item.close.toFixed(2)}
                          </td>
                          <td
                            className={`py-2 px-2 text-right font-mono tabular-nums ${
                              isPos ? 'text-bull' : 'text-bear'
                            }`}
                          >
                            {isPos ? '+' : ''}
                            {item.point_change.toFixed(2)}
                          </td>
                          <td
                            className={`py-2 px-2 text-right font-mono tabular-nums font-bold ${
                              isPos ? 'text-bull' : 'text-bear'
                            }`}
                          >
                            {isPos ? '+' : ''}
                            {item.pct_change.toFixed(2)}%
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-fg-muted">
                            {formatCompactNumber(item.volume)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>

            {/* G. Most Active Stocks */}
            <Card className="lg:col-span-6 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <Flame className="w-4 h-4 text-[var(--color-accent)]" />
                  <h2 className="font-bold text-sm text-fg">Most Active Stocks</h2>
                </div>
                <div className="psx-tab-track text-xs">
                  <button
                    onClick={() => setActiveMetricMode('volume')}
                    className={`px-3 py-1 rounded-full font-bold cursor-pointer ${
                      activeMetricMode === 'volume'
                        ? 'psx-nav-pill-active text-white'
                        : 'text-fg-muted hover:text-fg'
                    }`}
                  >
                    By Volume
                  </button>
                  <button
                    onClick={() => setActiveMetricMode('turnover')}
                    className={`px-3 py-1 rounded-full font-bold cursor-pointer ${
                      activeMetricMode === 'turnover'
                        ? 'psx-nav-pill-active text-white'
                        : 'text-fg-muted hover:text-fg'
                    }`}
                  >
                    By Turnover (PKR)
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="psx-table">
                  <thead className="psx-table-head">
                    <tr>
                      <th className="py-2 px-2">Symbol</th>
                      <th className="py-2 px-2 text-right">Price</th>
                      <th className="py-2 px-2 text-right">% Chg</th>
                      <th className="py-2 px-2 text-right">Volume</th>
                      <th className="py-2 px-2 text-right">Turnover</th>
                    </tr>
                  </thead>
                  <tbody>
                    {mostActiveList.map(item => {
                      const isPos = item.pct_change >= 0;
                      return (
                        <tr
                          key={item.symbol}
                          onClick={() => navigate(`/analysis/${item.symbol}`)}
                          className="psx-table-row cursor-pointer"
                        >
                          <td className="py-2 px-2">
                            <div className="font-mono font-bold text-fg">{item.symbol}</div>
                            <div className="text-[11px] text-fg-subtle truncate max-w-[140px]">
                              {item.company_name}
                            </div>
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-fg">
                            {item.close.toFixed(2)}
                          </td>
                          <td
                            className={`py-2 px-2 text-right font-mono tabular-nums font-bold ${
                              isPos ? 'text-bull' : 'text-bear'
                            }`}
                          >
                            {isPos ? '+' : ''}
                            {item.pct_change.toFixed(2)}%
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-fg">
                            {formatCompactNumber(item.volume)}
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-fg-muted">
                            PKR {formatCompactNumber(item.turnover)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          </section>

          {/* H. Market Trading Activity + I. Historical Market Analysis */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* H. Market Trading Activity */}
            <Card className="lg:col-span-5 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex items-center justify-between border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <Activity className="w-4 h-4 text-primary" />
                  <h2 className="font-bold text-sm text-fg">Market Trading Activity</h2>
                </div>
                <span className="text-[11px] font-mono text-fg-subtle">
                  Session {overview?.data_timestamp || 'N/A'}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="psx-metric-tile p-3.5 space-y-1">
                  <div className="text-[11px] text-fg-subtle font-medium">Total Market Volume</div>
                  <div className="text-xl font-black font-mono tabular-nums text-fg">
                    {formatCompactNumber(trading?.total_volume || 0)}
                  </div>
                  <div className="text-[10px] text-fg-muted">Shares traded across PSX</div>
                </div>
                <div className="psx-metric-tile p-3.5 space-y-1">
                  <div className="text-[11px] text-fg-subtle font-medium">Total Turnover</div>
                  <div className="text-xl font-black font-mono tabular-nums text-fg">
                    PKR {formatCompactNumber(trading?.total_turnover_pkr || 0)}
                  </div>
                  <div className="text-[10px] text-fg-muted">Aggregate traded value</div>
                </div>
              </div>

              {trading?.index_volume_history && trading.index_volume_history.length > 0 ? (
                <div className="space-y-2">
                  <div className="text-xs font-semibold text-fg-muted">
                    Historical KSE-100 Volume Trend
                  </div>
                  <div className="flex items-end gap-1 h-24 pt-2">
                    {(() => {
                      const maxV = Math.max(
                        1,
                        ...trading.index_volume_history.map(h => h.volume)
                      );
                      return trading.index_volume_history.slice(-30).map(h => (
                        <div
                          key={h.date}
                          title={`${h.date}: ${formatCompactNumber(h.volume)}`}
                          className="flex-1 bg-primary/70 hover:bg-primary rounded-t"
                          style={{ height: `${Math.max(6, (h.volume / maxV) * 100)}%` }}
                        />
                      ));
                    })()}
                  </div>
                </div>
              ) : (
                <div className="psx-subtile p-3 text-xs text-fg-muted flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 text-[var(--color-warning)] mt-0.5" />
                  <span>
                    Historical multi-session index volume series is not populated in{' '}
                    <code className="font-mono">market_indices.volume</code>; showing aggregate
                    latest-session volume &amp; turnover computed across {trading?.active_stocks || 0}{' '}
                    active equities.
                  </span>
                </div>
              )}
            </Card>

            {/* I. Historical Market Analysis */}
            <Card className="lg:col-span-7 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex items-center justify-between border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-primary" />
                  <h2 className="font-bold text-sm text-fg">Historical KSE-100 Risk &amp; Return</h2>
                </div>
                <span className="text-[11px] font-mono text-fg-subtle">
                  {hist?.start_date} → {hist?.end_date}
                </span>
              </div>

              {/* Multi-period Returns */}
              <div className="grid grid-cols-4 sm:grid-cols-7 gap-2">
                {['1W', '1M', '3M', '6M', '1Y', '5Y', 'ALL'].map(period => {
                  const val = hist?.returns?.[period];
                  const isPos = (val ?? 0) >= 0;
                  return (
                    <div key={period} className="psx-metric-tile p-2.5 text-center space-y-1">
                      <div className="text-[10px] font-bold text-fg-subtle uppercase">{period}</div>
                      <div
                        className={`text-xs sm:text-sm font-black font-mono tabular-nums ${
                          val === null || val === undefined
                            ? 'text-fg-muted'
                            : isPos
                            ? 'text-bull'
                            : 'text-bear'
                        }`}
                      >
                        {val === null || val === undefined
                          ? 'N/A'
                          : `${isPos ? '+' : ''}${val.toFixed(2)}%`}
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Highs, Lows, Drawdown & Volatility */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="psx-subtile p-3 space-y-1">
                  <div className="text-fg-subtle text-[11px]">52-Week High / Low</div>
                  <div className="font-mono font-bold tabular-nums text-fg">
                    {hist?.high_52w?.toLocaleString() ?? 'N/A'}
                  </div>
                  <div className="font-mono text-[11px] text-fg-muted tabular-nums">
                    Low: {hist?.low_52w?.toLocaleString() ?? 'N/A'}
                  </div>
                </div>
                <div className="psx-subtile p-3 space-y-1">
                  <div className="text-fg-subtle text-[11px]">All-Time High</div>
                  <div className="font-mono font-bold tabular-nums text-fg">
                    {hist?.all_time_high?.toLocaleString() ?? 'N/A'}
                  </div>
                  <div className="font-mono text-[11px] text-fg-muted">
                    {hist?.all_time_high_date || ''}
                  </div>
                </div>
                <div className="psx-subtile p-3 space-y-1">
                  <div className="text-fg-subtle text-[11px]">Max Drawdown (1Y / All)</div>
                  <div className="font-mono font-bold tabular-nums text-bear">
                    {hist?.max_drawdown_1y_pct !== null && hist?.max_drawdown_1y_pct !== undefined
                      ? `${hist.max_drawdown_1y_pct.toFixed(2)}%`
                      : 'N/A'}
                  </div>
                  <div className="font-mono text-[11px] text-fg-muted tabular-nums">
                    All-Time: {hist?.max_drawdown_all_pct?.toFixed(2) ?? 'N/A'}%
                  </div>
                </div>
                <div className="psx-subtile p-3 space-y-1">
                  <div className="text-fg-subtle text-[11px]">Annualized Volatility</div>
                  <div className="font-mono font-bold tabular-nums text-fg">
                    20D: {hist?.volatility_20d_pct?.toFixed(2) ?? 'N/A'}%
                  </div>
                  <div className="font-mono text-[11px] text-fg-muted tabular-nums">
                    1Y: {hist?.volatility_252d_pct?.toFixed(2) ?? 'N/A'}%
                  </div>
                </div>
              </div>
            </Card>
          </section>

          {/* J. Detailed Market Sentiment + K. AI Market Intelligence */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* J. Detailed Market Sentiment */}
            <div className="lg:col-span-5 space-y-4">
              <FearGreedGauge
                score={overview?.sentiment.score}
                explanation={overview?.sentiment.methodology}
                updatedLabel={`As of ${overview?.data_timestamp || 'EOD'}`}
              />
              <Card className="p-4 space-y-2.5">
                <div className="text-xs font-bold uppercase tracking-wider text-fg-muted">
                  Sentiment Factor Breakdown
                </div>
                <div className="space-y-2">
                  {(overview?.sentiment.components || []).map(comp => (
                    <div key={comp.key} className="space-y-1 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-fg">{comp.label}</span>
                        <span className="font-mono tabular-nums font-bold text-fg">
                          {comp.available && comp.score !== null
                            ? `${comp.score.toFixed(1)}/100 (${Math.round(comp.weight * 100)}%)`
                            : 'Excluded (0 rows)'}
                        </span>
                      </div>
                      <div className="text-[11px] text-fg-muted">{comp.detail}</div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>

            {/* K. AI Market Intelligence */}
            <Card className="lg:col-span-7 p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
                <div className="flex items-center gap-2">
                  <Bot className="w-4 h-4 text-secondary" />
                  <h2 className="font-bold text-sm text-fg">AI Market Intelligence</h2>
                </div>
                <Badge variant="plum" size="sm">
                  Data-Grounded • {overview?.ai_market_intelligence.as_of_date}
                </Badge>
              </div>

              <div className="p-3.5 rounded-xl bg-primary/10 border border-primary/20 text-xs sm:text-sm font-semibold text-fg">
                {overview?.ai_market_intelligence.headline}
              </div>

              <div className="space-y-3">
                {(overview?.ai_market_intelligence.observations || []).map(obs => (
                  <div key={obs.topic} className="psx-subtile p-3.5 space-y-1">
                    <div className="text-xs font-bold text-primary">{obs.topic}</div>
                    <p className="text-xs text-fg-muted leading-relaxed">{obs.detail}</p>
                  </div>
                ))}
              </div>
            </Card>
          </section>
        </>
      )}

      {/* Sector Constituent Drill-Down Modal */}
      {selectedSector && (
        <div
          className="psx-modal-backdrop items-center justify-center"
          onClick={() => setSelectedSector(null)}
        >
          <div
            className="psx-modal-panel max-w-2xl max-h-[82vh] flex flex-col"
            onClick={e => e.stopPropagation()}
          >
            <div className="p-4 border-b border-divider flex items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-base text-fg">{selectedSector.sector}</h3>
                <p className="text-xs text-fg-muted">
                  {selectedSector.stock_count} constituents • Avg{' '}
                  <span
                    className={
                      selectedSector.avg_pct_change >= 0 ? 'text-bull font-bold' : 'text-bear font-bold'
                    }
                  >
                    {selectedSector.avg_pct_change >= 0 ? '+' : ''}
                    {selectedSector.avg_pct_change.toFixed(2)}%
                  </span>
                </p>
              </div>
              <button
                onClick={() => setSelectedSector(null)}
                aria-label="Close sector modal"
                className="p-1.5 rounded-full hover:bg-bg-elevated text-fg-muted hover:text-fg cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-4 overflow-y-auto">
              <table className="psx-table">
                <thead className="psx-table-head">
                  <tr>
                    <th className="py-2 px-2">Symbol</th>
                    <th className="py-2 px-2 text-right">Price</th>
                    <th className="py-2 px-2 text-right">% Chg</th>
                    <th className="py-2 px-2 text-right">Volume</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedSector.constituents.map(st => {
                    const isPos = st.pct_change >= 0;
                    return (
                      <tr
                        key={st.symbol}
                        onClick={() => {
                          setSelectedSector(null);
                          navigate(`/analysis/${st.symbol}`);
                        }}
                        className="psx-table-row cursor-pointer"
                      >
                        <td className="py-2 px-2">
                          <div className="font-mono font-bold text-fg">{st.symbol}</div>
                          <div className="text-[11px] text-fg-subtle truncate max-w-[220px]">
                            {st.company_name}
                          </div>
                        </td>
                        <td className="py-2 px-2 text-right font-mono tabular-nums text-fg">
                          {st.close.toFixed(2)}
                        </td>
                        <td
                          className={`py-2 px-2 text-right font-mono tabular-nums font-bold ${
                            isPos ? 'text-bull' : 'text-bear'
                          }`}
                        >
                          {isPos ? '+' : ''}
                          {st.pct_change.toFixed(2)}%
                        </td>
                        <td className="py-2 px-2 text-right font-mono tabular-nums text-fg-muted">
                          {formatCompactNumber(st.volume)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default MarketOverviewPage;
