import React from 'react';

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  interactive?: boolean;
  warm?: boolean;
  variant?: 'default' | 'warm' | 'accent' | 'highlight';
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const PADDING_CLASSES = {
  none: 'p-0',
  sm: 'p-4',
  md: 'p-5',
  lg: 'p-6',
};

const VARIANT_CLASSES = {
  default: 'bg-surface text-ink',
  warm: 'bg-surface-warm text-ink',
  accent: 'bg-accent text-white',
  highlight: 'bg-highlight text-[#111111]',
};

export const Card: React.FC<CardProps> = ({
  children,
  interactive = false,
  warm = false,
  variant,
  padding = 'md',
  className = '',
  ...rest
}) => {
  const resolvedVariant = variant || (warm ? 'warm' : 'default');
  return (
    <div
      className={`rounded-panel ${VARIANT_CLASSES[resolvedVariant]} ${
        interactive ? 'nb-card-interactive' : 'nb-border nb-shadow-md'
      } ${PADDING_CLASSES[padding]} ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
};
