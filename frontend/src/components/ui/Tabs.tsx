import React from 'react';

export interface TabItem {
  id: string;
  label: string;
  badge?: string | number;
  icon?: React.ReactNode;
}

interface TabsProps {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  className?: string;
}

export const Tabs: React.FC<TabsProps> = ({ items, activeId, onChange, className = '' }) => {
  return (
    <div
      role="tablist"
      className={`inline-flex flex-wrap gap-2 p-1.5 rounded-[18px] bg-surface-warm nb-border ${className}`}
    >
      {items.map((item) => {
        const isActive = item.id === activeId;
        return (
          <button
            key={item.id}
            role="tab"
            type="button"
            aria-selected={isActive}
            onClick={() => onChange(item.id)}
            className={`min-h-[44px] inline-flex items-center gap-2 px-4 py-2 rounded-[14px] font-display font-bold text-sm transition-all ${
              isActive
                ? 'bg-highlight text-[#111111] nb-border nb-shadow-sm'
                : 'bg-transparent text-ink hover:bg-surface/60 border-2 border-transparent'
            }`}
          >
            {item.icon}
            <span>{item.label}</span>
            {item.badge !== undefined && (
              <span className="px-2 py-0.5 text-xs rounded-pill bg-surface text-ink nb-border">
                {item.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
};
