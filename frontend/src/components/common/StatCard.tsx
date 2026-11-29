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
    <Card className={cn("p-4 sm:p-5 flex flex-col justify-between", className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-[#77736C] dark:text-[#9E988E]">
          {title}
        </span>
        {icon && (
          <div className="p-2 rounded-xl bg-[#2F7D68]/10 text-[#2F7D68] dark:text-[#3DA88D] flex-shrink-0">
            {icon}
          </div>
        )}
      </div>

      <div className="mt-3 space-y-1">
        <div className="text-xl sm:text-2xl font-black font-mono text-[#252A2B] dark:text-[#F4EFE6] tracking-tight">
          {value}
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-0.5">
          {change !== undefined && (
            <span
              className={cn(
                "inline-flex items-center text-xs font-bold font-mono px-2 py-0.5 rounded-full border",
                isPositive
                  ? "bg-[#287A50]/12 text-[#287A50] dark:text-[#34A86E] border-[#287A50]/25"
                  : isPositive === false
                  ? "bg-[#C64C4C]/12 text-[#C64C4C] dark:text-[#E05C5C] border-[#C64C4C]/25"
                  : "bg-[#77736C]/10 text-[#77736C] border-[#77736C]/20"
              )}
            >
              {change}
            </span>
          )}
          {subtitle && (
            <span className="text-[11px] text-[#77736C] dark:text-[#9E988E] truncate">
              {subtitle}
            </span>
          )}
        </div>
      </div>
    </Card>
  );
};
