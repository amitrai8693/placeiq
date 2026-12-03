import React from 'react';

export type BadgeVariant = 'neutral' | 'accent' | 'highlight' | 'success' | 'warning' | 'danger';

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral: 'bg-surface-warm text-ink',
  accent: 'bg-accent text-white',
  highlight: 'bg-highlight text-[#111111]',
  success: 'bg-[#DCFCE7] text-[#14532D]',
  warning: 'bg-[#FEF3C7] text-[#78350F]',
  danger: 'bg-[#FEE2E2] text-[#7F1D1D]',
};

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'neutral',
  className = '',
}) => {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-pill px-2.5 py-0.5 text-xs font-display font-bold nb-border ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
};
