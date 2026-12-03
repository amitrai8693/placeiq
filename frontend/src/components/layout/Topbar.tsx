import React, { useState } from 'react';
import { Accessibility, Bell, LogOut, Menu, Moon, Sun } from 'lucide-react';
import { SearchBar } from '../ui/SearchBar';
import { Button } from '../ui/Button';
import { useAccessibility } from '../../context/AccessibilityContext';
import { AccessibilityPanel } from './AccessibilityPanel';

interface TopbarProps {
  userName: string;
  userRole: string;
  unreadCount?: number;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  onSearchSubmit?: () => void;
  onOpenNotifications?: () => void;
  onOpenMobileMenu: () => void;
  onLogout: () => void;
}

export const Topbar: React.FC<TopbarProps> = ({
  userName,
  userRole,
  unreadCount = 0,
  searchQuery = '',
  onSearchChange,
  onSearchSubmit,
  onOpenNotifications,
  onOpenMobileMenu,
  onLogout,
}) => {
  const { settings, toggleTheme } = useAccessibility();
  const [a11yOpen, setA11yOpen] = useState(false);

  return (
    <>
      <header className="sticky top-0 z-30 bg-surface border-b-2 border-ink px-4 sm:px-6 py-3 flex items-center justify-between gap-3 no-print">
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="md:hidden min-w-[44px] min-h-[44px] rounded-[14px] bg-surface-warm nb-interactive flex items-center justify-center shrink-0"
          >
            <Menu className="w-5 h-5" />
          </button>

          {onSearchChange && (
            <div className="max-w-md w-full hidden sm:block">
              <SearchBar
                value={searchQuery}
                onChange={onSearchChange}
                onSubmit={onSearchSubmit}
                placeholder="Search jobs, companies, roles, alumni..."
                ariaLabel="Global search"
              />
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={settings.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            title="Toggle theme"
            className="min-w-[44px] min-h-[44px] rounded-[14px] bg-surface-warm nb-interactive flex items-center justify-center"
          >
            {settings.theme === 'dark' ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
          </button>

          <button
            type="button"
            onClick={() => setA11yOpen(true)}
            aria-label="Open accessibility settings"
            title="Accessibility"
            className="min-w-[44px] min-h-[44px] rounded-[14px] bg-surface-warm nb-interactive flex items-center justify-center"
          >
            <Accessibility className="w-5 h-5" />
          </button>

          {onOpenNotifications && (
            <button
              type="button"
              onClick={onOpenNotifications}
              aria-label={`Notifications (${unreadCount} unread)`}
              className="relative min-w-[44px] min-h-[44px] rounded-[14px] bg-surface-warm nb-interactive flex items-center justify-center"
            >
              <Bell className="w-5 h-5" />
              {unreadCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 min-w-[20px] h-[20px] px-1 rounded-pill bg-accent text-white text-[11px] font-display font-extrabold nb-border flex items-center justify-center">
                  {unreadCount > 99 ? '99+' : unreadCount}
                </span>
              )}
            </button>
          )}

          <div className="hidden lg:flex flex-col text-right px-2">
            <span className="font-display font-bold text-sm leading-tight">{userName}</span>
            <span className="text-[11px] uppercase font-display font-bold text-muted">{userRole}</span>
          </div>

          <Button
            variant="secondary"
            size="sm"
            onClick={onLogout}
            icon={<LogOut className="w-4 h-4" />}
            aria-label="Log out"
          >
            <span className="hidden sm:inline">Logout</span>
          </Button>
        </div>
      </header>

      <AccessibilityPanel open={a11yOpen} onClose={() => setA11yOpen(false)} />
    </>
  );
};
