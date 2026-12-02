import React from 'react';
import { cn } from '@/utils/cn';

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  className?: string;
  elevated?: boolean;
  frosted?: boolean;
}

export const Card: React.FC<CardProps> = ({
  children,
  className = '',
  elevated = false,
  frosted = true,
  ...props
}) => {
  return (
    <div
      className={cn(
        frosted
          ? cn('psx-card', elevated && 'psx-card-elevated')
          : 'rounded-2xl transition-all duration-200 border border-border bg-surface shadow-[var(--shadow-card)] relative overflow-hidden',
        className
      )}
      {...props}
    >
      {/* Top subtle specular reflection line */}
      <div className="glass-specular-top absolute inset-x-0 top-0 h-[1px] pointer-events-none" />
      {children}
    </div>
  );
};
