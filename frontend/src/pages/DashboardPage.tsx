import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card } from '@/components/common/Card';
import { Badge } from '@/components/common/Badge';
import { Button } from '@/components/common/Button';
import { FearGreedGauge } from '@/components/charts/FearGreedGauge';
import { AnnouncementsCard } from '@/components/dashboard/AnnouncementsCard';
import { NewsSentimentCard } from '@/components/dashboard/NewsSentimentCard';
import { api } from '@/api/client';
import { useAuth } from '@/context/AuthContext';
import { MarketOverviewPayload, NewsArticle } from '@/types';
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  CalendarClock,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from 'lucide-react';

function getPsxSessionStatus(): { isOpen: boolean; label: string } {
  try {
    const now = new Date();
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'Asia/Karachi',
      weekday: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(now);

    const weekday = parts.find(p => p.type === 'weekday')?.value || '';
    const hour = parseInt(parts.find(p => p.type === 'hour')?.value || '0', 10);
    const minute = parseInt(parts.find(p => p.type === 'minute')?.value || '0', 10);
    const totalMinutes = hour * 60 + minute;
    const isWeekday = !['Sat', 'Sun'].includes(weekday);
    const isOpen = isWeekday && totalMinutes >= 9 * 60 + 30 && totalMinutes <= 15 * 60 + 30;
    return { isOpen, label: isOpen ? 'Market Open' : 'Market Closed' };
  } catch {
    return { isOpen: false, label: 'Market Closed' };
  }
}

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();

  const [overview, setOverview] = useState<MarketOverviewPayload | null>(null);
  const [news, setNews] = useState<NewsArticle[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadDashboard = async (forceRefresh = false) => {
    if (forceRefresh) setRefreshing(true);
    else setLoading(true);

    try {
      const [ovRes, newsRes] = await Promise.all([
        api.getMarketOverview(forceRefresh),
        api.getLatestSentiment('ALL', 'ALL', 8),
      ]);
      setOverview(ovRes.data);
      setNews(newsRes.data);
    } catch (err) {
      console.error('Error loading dashboard briefing:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadDashboard(false);
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await api.refreshNews();
    await loadDashboard(true);
  };

  const firstName = user?.name?.split(' ')[0] || 'Investor';
  const sessionStatus = getPsxSessionStatus();
  const kse100 = overview?.indices.find(i => i.index_symbol === 'KSE100');
  const kseClose = kse100?.close ?? 0;
  const ksePt = kse100?.point_change ?? 0;
  const ksePct = kse100?.pct_change ?? 0;
  const isKseUp = ksePt >= 0;

  const topGainer = overview?.top_gainers?.[0];
  const topLoser = overview?.top_losers?.[0];
  const mostActive = overview?.most_active_volume?.[0];
  const topSector = overview?.sectors?.[0];
  const bottomSector = overview?.sectors?.[overview.sectors.length - 1];

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Greeting & Daily Briefing Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-divider pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-fg">
              Welcome back, {firstName}
            </h1>
            <Badge variant={sessionStatus.isOpen ? 'bull' : 'subtle'} size="sm">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  sessionStatus.isOpen ? 'bg-bull animate-pulse' : 'bg-[var(--color-neutral-state)]'
                }`}
              />
              {sessionStatus.label}
            </Badge>
          </div>
          <p className="text-xs sm:text-sm text-fg-muted mt-1">
            Daily PSX market intelligence, corporate disclosures, economic news, and AI-grounded briefing.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            variant="glass"
            size="sm"
            onClick={handleRefresh}
            isLoading={refreshing}
            className="gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh Briefing</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigate('/market-overview')}
            className="gap-1.5"
          >
            <span>Market Overview</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Button>
        </div>
      </div>

      {/* Top Row: A. Market Status & Index Snapshot | B. Market Sentiment | F. Market Highlights */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        {/* A. Compact Market Status & KSE-100 Snapshot */}
        <Card elevated className="lg:col-span-4 p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between border-b border-divider pb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-primary" />
              <span className="font-semibold text-sm text-fg">PSX Market Status</span>
            </div>
            <Badge variant={sessionStatus.isOpen ? 'bull' : 'neutral'} size="sm">
              {sessionStatus.label}
            </Badge>
          </div>

          {loading && !overview ? (
            <div className="h-24 psx-loading-pulse rounded-xl bg-bg-elevated/40" />
          ) : kse100?.available ? (
            <div className="space-y-3">
              <div className="text-xs font-semibold uppercase tracking-wider text-fg-subtle">
                KSE-100 Benchmark Index
              </div>
              <div className="text-3xl font-black font-mono tabular-nums text-fg">
                {kseClose.toLocaleString(undefined, {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={isKseUp ? 'bull' : 'bear'} size="md">
                  {isKseUp ? (
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  ) : (
                    <ArrowDownRight className="w-3.5 h-3.5" />
                  )}
                  <span className="font-mono tabular-nums">
                    {isKseUp ? '+' : ''}
                    {ksePt.toFixed(2)} ({isKseUp ? '+' : ''}
                    {ksePct.toFixed(2)}%)
                  </span>
                </Badge>
              </div>
            </div>
          ) : (
            <div className="text-xs text-fg-muted">
              {kse100?.unavailable_reason || 'KSE-100 snapshot unavailable.'}
            </div>
          )}

          <div className="pt-3 border-t border-divider flex items-center justify-between text-[11px] text-fg-subtle">
            <span>Last Updated</span>
            <span className="font-mono">{overview?.data_timestamp || 'Unavailable'}</span>
          </div>
        </Card>

        {/* B. Compact PSX Market Sentiment Gauge */}
        <div className="lg:col-span-4 flex">
          <FearGreedGauge
            compact
            score={overview?.sentiment.score ?? 50}
            explanation={
              overview?.sentiment.methodology ||
              'Composite of Market Breadth, Momentum, Volatility & Sector Participation'
            }
            updatedLabel={`As of ${overview?.data_timestamp || 'EOD'}`}
            className="w-full justify-between"
          />
        </div>

        {/* F. Compact Market Highlights */}
        <Card className="lg:col-span-4 p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between border-b border-divider pb-3">
            <span className="font-semibold text-sm text-fg">Market Highlights</span>
            <button
              onClick={() => navigate('/market-overview')}
              className="text-xs font-semibold text-primary hover:underline flex items-center gap-1 cursor-pointer"
            >
              <span>Full Rankings</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => topGainer && navigate(`/analysis/${topGainer.symbol}`)}
              className="psx-metric-tile p-3 text-left hover:border-primary/50 transition-colors cursor-pointer"
            >
              <div className="text-[10px] font-bold uppercase text-fg-subtle">Top Gainer</div>
              <div className="text-sm font-black font-mono text-fg mt-0.5">
                {topGainer?.symbol || '—'}
              </div>
              <div className="text-xs font-mono font-bold text-bull tabular-nums">
                {topGainer ? `+${topGainer.pct_change.toFixed(2)}%` : 'N/A'}
              </div>
            </button>

            <button
              onClick={() => topLoser && navigate(`/analysis/${topLoser.symbol}`)}
              className="psx-metric-tile p-3 text-left hover:border-primary/50 transition-colors cursor-pointer"
            >
              <div className="text-[10px] font-bold uppercase text-fg-subtle">Top Loser</div>
              <div className="text-sm font-black font-mono text-fg mt-0.5">
                {topLoser?.symbol || '—'}
              </div>
              <div className="text-xs font-mono font-bold text-bear tabular-nums">
                {topLoser ? `${topLoser.pct_change.toFixed(2)}%` : 'N/A'}
              </div>
            </button>

            <button
              onClick={() => mostActive && navigate(`/analysis/${mostActive.symbol}`)}
              className="psx-metric-tile p-3 text-left hover:border-primary/50 transition-colors cursor-pointer"
            >
              <div className="text-[10px] font-bold uppercase text-fg-subtle">Most Active</div>
              <div className="text-sm font-black font-mono text-fg mt-0.5">
                {mostActive?.symbol || '—'}
              </div>
              <div className="text-[11px] font-mono text-fg-muted tabular-nums">
                {mostActive ? `${(mostActive.volume / 1e6).toFixed(1)}M sh` : 'N/A'}
              </div>
            </button>

            <button
              onClick={() => navigate('/market-overview')}
              className="psx-metric-tile p-3 text-left hover:border-primary/50 transition-colors cursor-pointer"
            >
              <div className="text-[10px] font-bold uppercase text-fg-subtle">Sector Leader</div>
              <div className="text-xs font-bold text-fg truncate mt-0.5">
                {topSector?.sector || '—'}
              </div>
              <div className="text-xs font-mono font-bold text-bull tabular-nums">
                {topSector ? `${topSector.avg_pct_change >= 0 ? '+' : ''}${topSector.avg_pct_change.toFixed(2)}%` : 'N/A'}
              </div>
            </button>
          </div>

          {bottomSector && (
            <div className="pt-2 border-t border-divider flex items-center justify-between text-[11px] text-fg-muted">
              <span>Weakest Sector: <strong className="text-fg">{bottomSector.sector}</strong></span>
              <span className="font-mono font-bold text-bear tabular-nums">
                {bottomSector.avg_pct_change.toFixed(2)}%
              </span>
            </div>
          )}
        </Card>
      </section>

      {/* Middle Row: C. Latest Company Announcements | D. Latest Financial News */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-6 min-w-0">
          <AnnouncementsCard />
        </div>
        <div className="lg:col-span-6 min-w-0">
          <NewsSentimentCard news={news} />
        </div>
      </section>

      {/* E. AI Daily Market Briefing */}
      <Card elevated className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-divider pb-3">
          <div className="flex items-center gap-2.5">
            <div
              className="w-8 h-8 rounded-xl flex items-center justify-center text-white shadow-sm"
              style={{ background: 'var(--gradient-secondary)' }}
            >
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h2 className="font-bold text-base text-fg">AI Daily Market Briefing</h2>
              <p className="text-[11px] text-fg-muted">
                Source: {overview?.ai_daily_briefing.data_source || 'PSXpert Market Database'} • As of{' '}
                {overview?.ai_daily_briefing.as_of_date || overview?.data_timestamp || 'N/A'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate('/market-overview')}
            >
              View Full Analytics
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate('/analysis')}
              className="gap-1.5"
            >
              <span>Open AI Analysis</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3.5">
          {(overview?.ai_daily_briefing.sections || []).map(sec => (
            <div key={sec.id} className="psx-subtile p-3.5 space-y-1.5">
              <div className="text-xs font-bold text-primary">{sec.title}</div>
              <p className="text-xs text-fg-muted leading-relaxed">{sec.summary}</p>
            </div>
          ))}
        </div>
      </Card>

      {/* Bottom Row: G. Upcoming Corporate Events */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
          <div className="flex items-center gap-2">
            <CalendarClock className="w-4 h-4 text-primary" />
            <h2 className="font-bold text-sm text-fg">Upcoming Corporate Events</h2>
          </div>
          <button
            onClick={() => navigate('/insights#announcements')}
            className="text-xs font-semibold text-primary hover:underline flex items-center gap-1 cursor-pointer"
          >
            <span>Explore Disclosures</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        {overview?.corporate_events.available && overview.corporate_events.items.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {overview.corporate_events.items.slice(0, 6).map(ev => (
              <button
                key={ev.id}
                onClick={() => navigate(`/analysis/${ev.symbol}`)}
                className="psx-metric-tile p-3.5 text-left hover:border-primary/50 transition-colors cursor-pointer space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-xs text-primary">{ev.symbol}</span>
                  <span className="text-[11px] font-mono text-fg-subtle">{ev.date}</span>
                </div>
                <div className="text-xs font-semibold text-fg">{ev.title}</div>
                {ev.fiscal_period && (
                  <div className="text-[11px] text-fg-muted">{ev.fiscal_period}</div>
                )}
              </button>
            ))}
          </div>
        ) : (
          <div className="psx-subtile p-4 text-xs text-fg-muted">
            {overview?.corporate_events.unavailable_reason ||
              'No verified upcoming board meetings, financial results, or dividend events are currently stored in the local database.'}
          </div>
        )}
      </Card>
    </div>
  );
};

export default DashboardPage;
