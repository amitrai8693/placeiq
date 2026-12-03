import React from 'react';
import { NavLink } from 'react-router-dom';
import { GraduationCap, X } from 'lucide-react';

export interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  badge?: string | number;
}

interface SidebarProps {
  items: NavItem[];
  roleLabel: string;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  items,
  roleLabel,
  mobileOpen,
  onCloseMobile,
}) => {
  const navContent = (
    <div className="flex flex-col h-full bg-surface text-ink border-r-2 border-ink">
      <div className="flex items-center justify-between px-5 py-4 border-b-2 border-ink bg-surface-warm">
        <div className="flex items-center gap-2.5">
          <div className="w-10 h-10 rounded-[12px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center">
            <GraduationCap className="w-5 h-5" />
          </div>
          <div>
            <div className="font-display font-extrabold text-lg leading-none">PlaceIQ</div>
            <div className="text-[11px] font-display font-bold uppercase tracking-wider text-muted mt-0.5">
              {roleLabel}
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="md:hidden min-w-[44px] min-h-[44px] rounded-[12px] bg-surface nb-interactive flex items-center justify-center"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto p-3 flex flex-col gap-1.5">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onCloseMobile}
            end={item.to.split('/').length <= 2}
            className={({ isActive }) =>
              `min-h-[44px] flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-[14px] font-display font-bold text-sm transition-all ${
                isActive
                  ? 'bg-highlight text-[#111111] nb-border nb-shadow-sm'
                  : 'text-ink hover:bg-surface-warm border-2 border-transparent'
              }`
            }
          >
            <span className="flex items-center gap-2.5 truncate">
              {item.icon}
              <span className="truncate">{item.label}</span>
            </span>
            {item.badge !== undefined && item.badge !== 0 && (
              <span className="px-2 py-0.5 text-xs rounded-pill bg-accent text-white nb-border">
                {item.badge}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t-2 border-ink bg-surface-warm text-xs text-muted font-medium">
        <div className="font-display font-bold text-ink">AI Placement OS v1.0</div>
        <div>Campus Career Intelligence</div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:block w-64 shrink-0 h-screen sticky top-0 no-print">
        {navContent}
      </aside>

      {/* Mobile drawer sidebar */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 md:hidden flex bg-black/55 no-print"
          onClick={onCloseMobile}
        >
          <aside className="w-72 max-w-[85vw] h-full" onClick={(e) => e.stopPropagation()}>
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
};
