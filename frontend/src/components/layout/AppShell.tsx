import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Sidebar, NavItem } from './Sidebar';
import { Topbar } from './Topbar';
import { useAuth } from '../../context/AuthContext';

interface AppShellProps {
  navItems: NavItem[];
  roleLabel: string;
  userName: string;
  userRole: string;
  unreadCount?: number;
  children: React.ReactNode;
  floatingWidget?: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  navItems,
  roleLabel,
  userName,
  userRole,
  unreadCount = 0,
  children,
  floatingWidget,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const navigate = useNavigate();
  const { clearSession } = useAuth();

  const handleLogout = () => {
    clearSession();
    navigate('/login');
  };

  const basePrefix =
    userRole === 'admin' ? '/admin' : userRole === 'recruiter' ? '/recruiter' : '/student';

  return (
    <div className="min-h-screen flex text-ink">
      <Sidebar
        items={navItems}
        roleLabel={roleLabel}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          userName={userName}
          userRole={userRole}
          unreadCount={unreadCount}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onSearchSubmit={() => {
            if (searchQuery.trim()) {
              navigate(`${basePrefix}/search?q=${encodeURIComponent(searchQuery.trim())}`);
            }
          }}
          onOpenNotifications={() => navigate(`${basePrefix}/notifications`)}
          onOpenMobileMenu={() => setMobileOpen(true)}
          onLogout={handleLogout}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 pb-24 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
      {floatingWidget}
    </div>
  );
};
