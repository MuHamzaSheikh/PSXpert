import React from 'react';
import { cn } from '@/utils/cn';

interface BadgeProps {
  variant?: 'bull' | 'bear' | 'neutral' | 'brand' | 'subtle' | 'plum' | 'jade' | 'copper';
  size?: 'sm' | 'md';
  children: React.ReactNode;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  variant = 'subtle',
  size = 'sm',
  children,
  className = '',
}) => {
  const sizeStyles = {
    sm: 'text-[11px] px-2 py-0.5',
    md: 'text-xs px-2.5 py-1',
  };

  const variantStyles = {
    bull: 'psx-badge-bull',
    bear: 'psx-badge-bear',
    neutral: 'psx-badge-neutral',
    brand: 'psx-badge-brand',
    plum: 'psx-badge-plum',
    jade: 'psx-badge-jade',
    copper: 'psx-badge-copper',
    subtle: 'psx-badge-subtle',
  };

  return (
    <span className={cn('psx-badge', sizeStyles[size], variantStyles[variant], className)}>
      {children}
    </span>
  );
};
