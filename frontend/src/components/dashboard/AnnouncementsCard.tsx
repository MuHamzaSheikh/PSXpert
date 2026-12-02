import React from 'react';
import { Card } from '@/components/common/Card';
import { FileSpreadsheet, ExternalLink, ArrowRight, Award, Calendar } from 'lucide-react';
import { MOCK_ANNOUNCEMENTS } from '@/api/mockData';
import { useNavigate } from 'react-router-dom';

export const AnnouncementsCard: React.FC = () => {
  const navigate = useNavigate();

  return (
    // `@container`: the inner grid chooses its column count from the width of *this card* (it sits in
    // a 1/3 or 1/2 dashboard column), not from the viewport. Viewport breakpoints (`md:`) forced two
    // announcement columns into a ~400px card, so each tile was ~170px and its content overflowed.
    <Card className="@container p-4 sm:p-5 space-y-4 min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-border pb-3">
        <div className="flex items-center gap-2 min-w-0">
          <FileSpreadsheet className="w-4 h-4 shrink-0 text-brand-600 dark:text-brand-400" />
          <span className="font-semibold text-sm text-fg">Latest Company Announcements</span>
        </div>
        <button
          onClick={() => navigate('/insights#announcements')}
          className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 whitespace-nowrap"
        >
          <span>View All PSX Filings</span>
          <ArrowRight className="w-3.5 h-3.5 shrink-0" />
        </button>
      </div>

      <div className="grid grid-cols-1 @min-[34rem]:grid-cols-2 gap-4">
        {MOCK_ANNOUNCEMENTS.map(ann => {
          const isPos = ann.sentiment === 'POSITIVE';
          return (
            <div
              key={ann.id}
              className="min-w-0 p-4 rounded-xl border border-border bg-bg-elevated/40 hover:bg-bg-elevated/80 transition-all flex flex-col justify-between gap-3"
            >
              <div className="space-y-2 min-w-0">
                {/* Symbol + company name on the left, sentiment badge pinned right (never shrinks) */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 min-w-0">
                    <span className="shrink-0 font-mono font-bold text-xs px-2 py-0.5 rounded bg-brand-500/10 text-brand-600 dark:text-brand-400 border border-brand-500/20">
                      {ann.symbol}
                    </span>
                    <span className="text-xs text-fg-subtle min-w-0 break-words" title={ann.company_name}>
                      {ann.company_name}
                    </span>
                  </div>
                  <span
                    className={`shrink-0 whitespace-nowrap text-[10px] px-2 py-0.5 rounded-full font-bold border ${
                      isPos ? 'bg-bull-bg text-bull border-bull/30' : 'bg-amber-500/10 text-amber-500 border-amber-500/20'
                    }`}
                  >
                    {ann.sentiment}
                  </span>
                </div>

                <h3 className="font-semibold text-xs sm:text-sm text-fg leading-snug break-words">{ann.title}</h3>
              </div>

              {/* Structured Fact Box */}
              <div className="p-2.5 rounded-lg bg-bg-card border border-border/80 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-xs">
                <span className="text-fg-subtle flex items-center gap-1.5 whitespace-nowrap">
                  <Award className="w-3.5 h-3.5 shrink-0 text-brand-600 dark:text-brand-400" />
                  <span>Key Action / Metric:</span>
                </span>
                <span className="font-mono font-bold text-fg min-w-0 break-words ml-auto text-right">{ann.payout}</span>
              </div>

              {/* Bottom Actions */}
              <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 pt-1 text-xs text-fg-subtle">
                <span className="flex items-center gap-1 whitespace-nowrap">
                  <Calendar className="w-3 h-3 shrink-0" />
                  <span>{ann.posting_date}</span>
                </span>

                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <a
                    href={ann.document_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 whitespace-nowrap text-brand-600 dark:text-brand-400 hover:underline font-medium"
                  >
                    <span>Official PDF</span>
                    <ExternalLink className="w-3 h-3 shrink-0" />
                  </a>
                  <button
                    onClick={() => navigate(`/analysis/${ann.symbol}`)}
                    className="whitespace-nowrap hover:text-fg font-medium"
                  >
                    Analyze
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
};
