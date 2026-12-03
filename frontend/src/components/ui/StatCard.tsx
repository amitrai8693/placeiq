import React from 'react';
import { Card } from './Card';

interface StatCardProps {
  label: string;
  value: string | number;
  delta?: string;
  deltaTone?: 'positive' | 'negative' | 'neutral';
  icon?: React.ReactNode;
  accent?: boolean;
  highlight?: boolean;
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  delta,
  deltaTone = 'neutral',
  icon,
  accent = false,
  highlight = false,
}) => {
  const cardVariant = highlight ? 'highlight' : accent ? 'accent' : 'default';
  const mutedClass = accent ? 'text-white/90' : highlight ? 'text-[#111111]/85' : 'text-muted';

  const deltaClass =
    deltaTone === 'positive'
      ? 'bg-[#DCFCE7] text-[#14532D]'
      : deltaTone === 'negative'
      ? 'bg-[#FEE2E2] text-[#7F1D1D]'
      : 'bg-surface-warm text-ink';

  return (
    <Card variant={cardVariant} className="flex flex-col justify-between gap-3">
      <div className="flex items-start justify-between gap-2">
        <span className={`text-xs font-display font-bold uppercase tracking-wider ${mutedClass}`}>
          {label}
        </span>
        {icon && (
          <div className="w-9 h-9 rounded-[12px] nb-border bg-surface text-ink flex items-center justify-center shrink-0 nb-shadow-sm">
            {icon}
          </div>
        )}
      </div>
      <div className="flex items-end justify-between gap-2 flex-wrap">
        <div className="text-3xl font-display font-extrabold leading-none">{value}</div>
        {delta && (
          <span
            className={`text-xs font-display font-bold px-2.5 py-1 rounded-pill nb-border ${deltaClass}`}
          >
            {delta}
          </span>
        )}
      </div>
    </Card>
  );
};
