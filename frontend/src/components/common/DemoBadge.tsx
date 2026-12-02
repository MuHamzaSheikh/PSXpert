import React from 'react';
import { Sparkles } from 'lucide-react';
import { cn } from '@/utils/cn';

interface DemoBadgeProps {
  label?: string;
  className?: string;
  tooltip?: string;
}

export const DemoBadge: React.FC<DemoBadgeProps> = ({
  label = 'Demo Data',
  className = '',
  tooltip = 'This feature uses simulated research models while the backend agent pipeline is in active training.',
}) => {
  return (
    <span
      className={cn('psx-badge psx-badge-neutral px-2 py-0.5 text-[11px]', className)}
      title={tooltip}
    >
      <Sparkles className="w-3 h-3 animate-pulse" />
      <span>{label}</span>
    </span>
  );
};
