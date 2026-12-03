import React from 'react';
import { X } from 'lucide-react';

interface ChipProps {
  children: React.ReactNode;
  active?: boolean;
  onClick?: () => void;
  onRemove?: () => void;
  className?: string;
}

export const Chip: React.FC<ChipProps> = ({
  children,
  active = false,
  onClick,
  onRemove,
  className = '',
}) => {
  const baseClass = `inline-flex items-center gap-1.5 rounded-pill px-3.5 py-1.5 text-xs font-display font-bold nb-border min-h-[36px] select-none ${
    active ? 'bg-highlight text-[#111111]' : 'bg-surface text-ink'
  } ${onClick ? 'cursor-pointer nb-interactive' : 'nb-shadow-sm'} ${className}`;

  if (onClick) {
    return (
      <button type="button" onClick={onClick} className={baseClass}>
        <span>{children}</span>
        {onRemove && (
          <span
            role="button"
            tabIndex={0}
            aria-label="Remove"
            onClick={(e) => {
              e.stopPropagation();
              onRemove();
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.stopPropagation();
                onRemove();
              }
            }}
            className="ml-1 rounded-full p-0.5 hover:bg-black/10"
          >
            <X className="w-3 h-3" />
          </span>
        )}
      </button>
    );
  }

  return (
    <span className={baseClass}>
      <span>{children}</span>
      {onRemove && (
        <button
          type="button"
          onClick={onRemove}
          aria-label="Remove"
          className="ml-1 rounded-full p-0.5 hover:bg-black/10"
        >
          <X className="w-3 h-3" />
        </button>
      )}
    </span>
  );
};
