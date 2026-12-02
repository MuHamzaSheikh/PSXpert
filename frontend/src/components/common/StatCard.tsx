import React from 'react';
import { cn } from '@/utils/cn';
import { Card } from './Card';

interface StatCardProps {
  title: string;
  value: string | number;
  change?: string | number;
  isPositive?: boolean;
  subtitle?: string;
  icon?: React.ReactNode;
  trend?: 'up' | 'down' | 'neutral';
  className?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  change,
  isPositive,
  subtitle,
  icon,
  className = '',
}) => {
  return (
    <Card className={cn('p-4 sm:p-5 flex flex-col justify-between', className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-fg-muted">
          {title}
        </span>
        {icon && (
          <div className="p-2 rounded-xl bg-deep-jade/10 text-primary flex-shrink-0">
            {icon}
          </div>
        )}
      </div>

      <div className="mt-3 space-y-1">
        <div className="text-xl sm:text-2xl font-black font-mono text-fg tracking-tight">
          {value}
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-0.5">
          {change !== undefined && (
            <span
              className={cn(
                'psx-badge text-xs font-bold font-mono px-2 py-0.5',
                isPositive
                  ? 'psx-badge-bull'
                  : isPositive === false
                  ? 'psx-badge-bear'
                  : 'psx-badge-subtle'
              )}
            >
              {change}
            </span>
          )}
          {subtitle && (
            <span className="text-[11px] text-fg-muted truncate">
              {subtitle}
            </span>
          )}
        </div>
      </div>
    </Card>
  );
};
