import React from 'react';

interface SkeletonProps {
  className?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({ className = 'h-6 w-full' }) => {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded-[12px] bg-surface-warm nb-border border-ink/25 ${className}`}
    />
  );
};
