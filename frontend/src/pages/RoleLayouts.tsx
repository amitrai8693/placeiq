import React from 'react';
import { Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  Calendar,
  Compass,
  FileCheck2,
  FileText,
  Gauge,
  Layers,
  LayoutDashboard,
  Map,
  Settings,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Upload,
  User,
  RefreshCw,
  Users,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { NavItem } from '../components/layout/Sidebar';
import { useAuth } from '../context/AuthContext';
import { CareerChatbotWidget } from '../components/chat/CareerChatbotWidget';
import { apiFetch } from '../lib/api';

export const STUDENT_NAV: NavItem[] = [
  { to: '/dashboard', label: 'Overview', icon: <LayoutDashboard className="w-4 h-4" /> },
  { to: '/student/profile', label: 'Profile & Skills', icon: <User className="w-4 h-4" /> },
  { to: '/student/resume-builder', label: 'Resume Builder', icon: <FileText className="w-4 h-4" /> },
  { to: '/student/resume-analyzer', label: 'AI Resume Analyzer', icon: <FileCheck2 className="w-4 h-4" /> },
  { to: '/student/prediction', label: 'Placement Prediction', icon: <Gauge className="w-4 h-4" /> },
  { to: '/student/skill-gap', label: 'Skill Gap', icon: <Compass className="w-4 h-4" /> },
  { to: '/student/roadmap', label: 'Learning Roadmap', icon: <Map className="w-4 h-4" /> },
  { to: '/student/jobs', label: 'Jobs & Drives', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/student/applications', label: 'Applications', icon: <Sparkles className="w-4 h-4" /> },
  { to: '/student/practice', label: 'Practice Zone', icon: <BookOpen className="w-4 h-4" /> },
  { to: '/student/mock-interview', label: 'Mock Interview', icon: <Bot className="w-4 h-4" /> },
  { to: '/student/trends', label: 'Market Trends', icon: <TrendingUp className="w-4 h-4" /> },
  { to: '/student/timscdr-about-placement', label: 'About Placement', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/student/timscdr-placements', label: 'TIMSCDR Placements', icon: <Building2 className="w-4 h-4" /> },
  { to: '/student/alumni', label: 'Alumni Hub', icon: <Award className="w-4 h-4" /> },
  { to: '/student/timscdr-activities', label: 'Alumni Activities', icon: <Calendar className="w-4 h-4" /> },
  { to: '/student/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/student/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

export const TPO_NAV: NavItem[] = [
  { to: '/tpo', label: 'TPO Analytics', icon: <BarChart3 className="w-4 h-4" /> },
  { to: '/tpo/import', label: 'Import Roster', icon: <Upload className="w-4 h-4" /> },
  { to: '/tpo/batches', label: 'Batches (A–E)', icon: <Layers className="w-4 h-4" /> },
  { to: '/tpo/students', label: 'Students & CSV', icon: <Users className="w-4 h-4" /> },
  { to: '/tpo/at-risk', label: 'At-Risk Radar', icon: <AlertTriangle className="w-4 h-4" /> },
  { to: '/tpo/drives', label: 'Drives & Jobs', icon: <Calendar className="w-4 h-4" /> },
  { to: '/tpo/reports', label: 'Reports & Export', icon: <FileText className="w-4 h-4" /> },
  { to: '/tpo/trends', label: 'Market Trends', icon: <TrendingUp className="w-4 h-4" /> },
  { to: '/tpo/timscdr-about-placement', label: 'About Placement', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/tpo/timscdr-placements', label: 'TIMSCDR Placements', icon: <Building2 className="w-4 h-4" /> },
  { to: '/tpo/alumni', label: 'Alumni Hub', icon: <Award className="w-4 h-4" /> },
  { to: '/tpo/timscdr-activities', label: 'Alumni Activities', icon: <Calendar className="w-4 h-4" /> },
  { to: '/tpo/timscdr-sync', label: 'TIMSCDR Sync', icon: <RefreshCw className="w-4 h-4" /> },
  { to: '/tpo/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/tpo/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

export const ADMIN_PANEL_NAV: NavItem[] = [
  { to: '/admin-panel', label: 'Admin Control Panel', icon: <ShieldCheck className="w-4 h-4" /> },
  { to: '/admin-panel/timscdr-about-placement', label: 'About Placement', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/admin-panel/timscdr-placements', label: 'TIMSCDR Placements', icon: <Building2 className="w-4 h-4" /> },
  { to: '/admin-panel/timscdr-sync', label: 'TIMSCDR Sync', icon: <RefreshCw className="w-4 h-4" /> },
  { to: '/admin-panel/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/admin-panel/settings', label: 'Account Settings', icon: <Settings className="w-4 h-4" /> },
];

function useUnreadCount() {
  const { data } = useQuery<{ unread_count: number }>({
    queryKey: ['notifications'],
    queryFn: () => apiFetch<{ unread_count: number }>('/common/notifications'),
    refetchInterval: 60_000,
  });
  return data?.unread_count || 0;
}

export const StudentLayout: React.FC = () => {
  const { user } = useAuth();
  const unread = useUnreadCount();
  return (
    <AppShell
      navItems={STUDENT_NAV}
      roleLabel="Student Portal"
      userName={user?.name || 'Student'}
      userRole="STUDENT"
      unreadCount={unread}
      floatingWidget={<CareerChatbotWidget />}
    >
      <Outlet />
    </AppShell>
  );
};

export const TpoLayout: React.FC = () => {
  const { user } = useAuth();
  const unread = useUnreadCount();
  return (
    <AppShell
      navItems={TPO_NAV}
      roleLabel="TPO Placement Cell"
      userName={user?.name || 'TPO Officer'}
      userRole="TPO"
      unreadCount={unread}
    >
      <Outlet />
    </AppShell>
  );
};

export const AdminPanelLayout: React.FC = () => {
  const { user } = useAuth();
  const unread = useUnreadCount();
  return (
    <AppShell
      navItems={ADMIN_PANEL_NAV}
      roleLabel="System Admin"
      userName={user?.name || 'Administrator'}
      userRole="ADMIN"
      unreadCount={unread}
    >
      <Outlet />
    </AppShell>
  );
};
