import React, { useState, useEffect } from 'react';
import { Card } from '@/components/common/Card';
import { DemoBadge } from '@/components/common/DemoBadge';
import { api } from '@/api/client';
import { NewsArticle } from '@/types';
import { MOCK_ANNOUNCEMENTS } from '@/api/mockData';
import {
  FileText,
  Newspaper,
  Tag,
  ExternalLink,
  Search,
  Filter,
  Brain,
  Calendar,
  Award,
  ChevronRight,
  TrendingUp,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const CATEGORIES = [
  { id: 'ALL', label: 'All Research & News' },
  { id: 'BANKING', label: 'Banking & Credit' },
  { id: 'MACRO_IMF', label: 'Macro & IMF' },
  { id: 'ENERGY_OIL', label: 'Energy & Oil' },
  { id: 'TECH_AI', label: 'Technology & Exports' },
  { id: 'CEMENT', label: 'Cement & Infrastructure' },
  { id: 'CORPORATE', label: 'Corporate & Earnings' },
];

export const ResearchInsightsPage: React.FC = () => {
  const navigate = useNavigate();
  const [activeCategory, setActiveCategory] = useState('ALL');
  const [sentimentFilter, setSentimentFilter] = useState<'ALL' | 'POSITIVE' | 'NEUTRAL' | 'NEGATIVE'>('ALL');
  const [news, setNews] = useState<NewsArticle[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    async function loadNews() {
      setLoading(true);
      try {
        const res = await api.getLatestSentiment(activeCategory, undefined, 40);
        setNews(res.data);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    loadNews();
  }, [activeCategory]);

  const filteredNews = news.filter(item => {
    // 1. Category check (ensures both client & server filter match)
    if (activeCategory !== 'ALL' && item.category !== activeCategory) {
      return false;
    }

    // 2. Sentiment filter check
    if (sentimentFilter !== 'ALL' && item.sentiment_label !== sentimentFilter) {
      return false;
    }

    // 3. Search query check
    if (searchQuery.trim() !== '') {
      const q = searchQuery.toUpperCase();
      const inHeadline = item.headline.toUpperCase().includes(q);
      const inSummary = item.summary.toUpperCase().includes(q);
      const inSymbols = item.symbols_mentioned?.some(s => s.toUpperCase().includes(q));
      const inImpacted = item.impacted_stocks?.some(s => s.toUpperCase().includes(q));
      if (!inHeadline && !inSummary && !inSymbols && !inImpacted) {
        return false;
      }
    }

    return true;
  });

  // Filter corporate announcements by search and category
  const filteredAnnouncements = MOCK_ANNOUNCEMENTS.filter(ann => {
    if (activeCategory !== 'ALL' && activeCategory !== 'CORPORATE') {
      // If user selected BANKING, only show banking filings, etc.
      if (activeCategory === 'BANKING' && ann.symbol !== 'MEBL') return false;
      if (activeCategory === 'ENERGY_OIL' && ann.symbol !== 'OGDC') return false;
      if (activeCategory === 'TECH_AI' && ann.symbol !== 'SYS') return false;
      if (activeCategory === 'CEMENT' && ann.symbol !== 'LUCK') return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toUpperCase();
      return ann.symbol.includes(q) || ann.title.toUpperCase().includes(q) || ann.company_name.toUpperCase().includes(q);
    }
    return true;
  });

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* 1. Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-fg">
              Research & Market Insights
            </h1>
            <DemoBadge label="FinBERT Transformer Feed" />
          </div>
          <p className="text-xs sm:text-sm text-fg-muted mt-1">
            Curated intelligence from Dawn Business, Business Recorder, and official PSX exchange regulatory filings.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-fg-subtle">
          <Brain className="w-4 h-4 text-brand-600 dark:text-brand-400" />
          <span>FinBERT Accuracy: 86.0% (Macro F1: 0.855)</span>
        </div>
      </div>

      {/* 2. Category Filter Chips & Search Bar */}
      <div className="space-y-3">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          {/* Category Pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs">
            {CATEGORIES.map(cat => (
              <button
                key={cat.id}
                onClick={() => setActiveCategory(cat.id)}
                className={`px-3.5 py-1.5 rounded-full font-semibold whitespace-nowrap border transition-all ${
                  activeCategory === cat.id
                    ? 'text-white border-secondary shadow-sm'
                    : 'bg-[var(--glass-bg-input)] border-border text-fg-muted hover:text-fg'
                }`}
                style={activeCategory === cat.id ? { background: 'var(--gradient-secondary)' } : undefined}
              >
                {cat.label}
              </button>
            ))}
          </div>

          {/* Search Bar */}
          <div className="relative max-w-xs w-full flex-shrink-0">
            <Search className="w-4 h-4 text-fg-muted absolute left-3.5 top-3 pointer-events-none" />
            <input
              type="text"
              placeholder="Search headlines or tickers..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="psx-search-pill pl-9 pr-3 h-10 text-xs truncate whitespace-nowrap"
            />
          </div>
        </div>

        {/* Sentiment Filter Strip & Status */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-divider text-xs">
          <div className="flex items-center gap-1.5">
            <span className="text-fg-muted text-[11px] font-medium mr-1">Sentiment:</span>
            {[
              { id: 'ALL', label: 'All Moods' },
              { id: 'POSITIVE', label: 'Bullish / Positive' },
              { id: 'NEUTRAL', label: 'Neutral' },
              { id: 'NEGATIVE', label: 'Bearish / Negative' },
            ].map(item => (
              <button
                key={item.id}
                onClick={() => setSentimentFilter(item.id as any)}
                className={`px-3 py-1 rounded-full text-[11px] font-semibold border transition-all ${
                  sentimentFilter === item.id
                    ? item.id === 'POSITIVE'
                      ? 'bg-bull text-white border-bull shadow-sm'
                      : item.id === 'NEGATIVE'
                      ? 'bg-bear text-white border-bear shadow-sm'
                      : 'bg-royal-plum text-white border-royal-plum shadow-sm'
                    : 'border-border bg-[var(--glass-bg-input)] text-fg-muted hover:text-fg'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-3 text-[11px] text-fg-muted">
            <span>Showing <strong className="text-fg font-mono">{filteredNews.length}</strong> stories</span>
            {(activeCategory !== 'ALL' || sentimentFilter !== 'ALL' || searchQuery.trim() !== '') && (
              <button
                onClick={() => {
                  setActiveCategory('ALL');
                  setSentimentFilter('ALL');
                  setSearchQuery('');
                }}
                className="text-primary font-semibold hover:underline"
              >
                Reset filters
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 3. News Articles Feed */}
      {filteredNews.length === 0 ? (
        <Card className="p-12 text-center space-y-3">
          <FileText className="w-10 h-10 text-fg-subtle mx-auto" />
          <h3 className="text-base font-bold text-fg">No research articles match your filters</h3>
          <p className="text-xs text-fg-muted max-w-md mx-auto">
            Try adjusting your search query, switching back to &ldquo;All Research &amp; News&rdquo;, or removing sentiment filters.
          </p>
          <button
            onClick={() => {
              setActiveCategory('ALL');
              setSentimentFilter('ALL');
              setSearchQuery('');
            }}
            className="px-4 py-2 rounded-xl bg-brand-500 text-white font-semibold text-xs hover:bg-brand-600 transition-colors"
          >
            Reset All Filters
          </button>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredNews.map(item => {
            const isPos = item.sentiment_label === 'POSITIVE';
            const isNeg = item.sentiment_label === 'NEGATIVE';
            const badgeClass = isPos
              ? 'bg-bull-bg text-bull border-bull/30'
              : isNeg
              ? 'bg-bear-bg text-bear border-bear/30'
              : 'bg-amber-500/10 text-amber-500 border-amber-500/20';

            return (
              <Card
                key={item.article_id}
                className="p-5 h-full flex flex-col justify-between space-y-3 hover:border-brand-500/50 hover:shadow-card transition-all"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-fg-muted">{item.publisher}</span>
                      <span className="text-fg-subtle">•</span>
                      <span className="text-fg-subtle text-[11px]">
                        {new Date(item.published_at).toLocaleDateString('en-US', {
                          month: 'short',
                          day: 'numeric',
                          year: 'numeric',
                        })}
                      </span>
                    </div>

                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold border ${badgeClass}`}>
                      {item.sentiment_label} ({Math.round(item.confidence * 100)}%)
                    </span>
                  </div>

                  <h3 className="font-bold text-sm sm:text-base text-fg leading-snug">
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors flex items-center justify-between gap-2"
                    >
                      <span>{item.headline}</span>
                      <ExternalLink className="w-3.5 h-3.5 text-fg-subtle flex-shrink-0" />
                    </a>
                  </h3>

                  {item.summary && (
                    <p className="text-xs text-fg-muted line-clamp-3 leading-relaxed">
                      {item.summary}
                    </p>
                  )}
                </div>

                {/* Impact Analysis Quote */}
                {item.impact_analysis && (
                  <div className="p-2.5 rounded-lg bg-bg-elevated/60 border border-border/80 text-[11px] text-fg-muted italic">
                    &ldquo;{item.impact_analysis}&rdquo;
                  </div>
                )}

                {/* Bottom Tags */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/50 text-xs">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {item.impacted_stocks?.map(sym => (
                      <button
                        key={sym}
                        onClick={() => navigate(`/analysis/${sym}`)}
                        className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-brand-500/10 text-brand-600 dark:text-brand-400 border border-brand-500/20 hover:bg-brand-500 hover:text-white transition-colors"
                      >
                        {sym}
                      </button>
                    ))}
                  </div>

                  <button
                    onClick={() => navigate(`/analysis/${item.impacted_stocks?.[0] || 'KSE100'}`)}
                    className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1"
                  >
                    <span>Analyze Stock</span>
                    <ChevronRight className="w-3 h-3" />
                  </button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* 4. Corporate Announcements Section */}
      <div id="announcements" className="pt-6">
        <div className="mb-4">
          <h2 className="text-xl font-bold tracking-tight text-fg">
            Exchange Filings, Payouts & Regulatory Disclosures
          </h2>
          <p className="text-xs text-fg-muted">
            Official PSX exchange documents with direct PDF source verification.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredAnnouncements.map(ann => (
            <Card
              key={ann.id}
              className="p-5 h-full flex flex-col justify-between space-y-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-xs px-2 py-0.5 rounded bg-brand-500/10 text-brand-600 dark:text-brand-400 border border-brand-500/20">
                      {ann.symbol}
                    </span>
                    <span className="text-xs text-fg-subtle">{ann.company_name}</span>
                  </div>
                  <span className="text-[10px] px-2 py-0.5 rounded-full font-bold bg-bull-bg text-bull border border-bull/30">
                    {ann.category}
                  </span>
                </div>

                <h3 className="font-bold text-xs sm:text-sm text-fg leading-snug">
                  {ann.title}
                </h3>
              </div>

              <div className="p-2.5 rounded-lg bg-bg-elevated border border-border flex items-center justify-between text-xs">
                <span className="text-fg-subtle flex items-center gap-1">
                  <Award className="w-3.5 h-3.5 text-brand-600" />
                  <span>Action / Payout:</span>
                </span>
                <span className="font-mono font-bold text-fg">{ann.payout}</span>
              </div>

              <div className="flex items-center justify-between text-xs text-fg-subtle pt-1">
                <span>{ann.posting_date}</span>
                <a
                  href={ann.document_url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 text-brand-600 dark:text-brand-400 hover:underline font-semibold"
                >
                  <span>Download Exchange PDF</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};
