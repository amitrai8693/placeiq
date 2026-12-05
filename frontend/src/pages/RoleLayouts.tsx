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
  Sparkles,
  TrendingUp,
  Upload,
  User,
  Users,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { NavItem } from '../components/layout/Sidebar';
import { useAuth } from '../context/AuthContext';
import { CareerChatbotWidget } from '../components/chat/CareerChatbotWidget';
import { apiFetch } from '../lib/api';

export const STUDENT_NAV: NavItem[] = [
  { to: '/student', label: 'Overview', icon: <LayoutDashboard className="w-4 h-4" /> },
  { to: '/student/profile', label: 'Profile & Skills', icon: <User className="w-4 h-4" /> },
  { to: '/student/resume-builder', label: 'Resume Builder', icon: <FileText className="w-4 h-4" /> },
  { to: '/student/resume-analyzer', label: 'AI Resume Analyzer', icon: <FileCheck2 className="w-4 h-4" /> },
  { to: '/student/prediction', label: 'ML Prediction', icon: <Gauge className="w-4 h-4" /> },
  { to: '/student/skill-gap', label: 'Skill Gap', icon: <Compass className="w-4 h-4" /> },
  { to: '/student/roadmap', label: 'Learning Roadmap', icon: <Map className="w-4 h-4" /> },
  { to: '/student/jobs', label: 'Jobs & Drives', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/student/applications', label: 'Applications', icon: <Sparkles className="w-4 h-4" /> },
  { to: '/student/practice', label: 'Practice Zone', icon: <BookOpen className="w-4 h-4" /> },
  { to: '/student/mock-interview', label: 'Mock Interview', icon: <Bot className="w-4 h-4" /> },
  { to: '/student/trends', label: 'Market Trends', icon: <TrendingUp className="w-4 h-4" /> },
  { to: '/student/alumni', label: 'Alumni Stories', icon: <Award className="w-4 h-4" /> },
  { to: '/student/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/student/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

export const ADMIN_NAV: NavItem[] = [
  { to: '/admin', label: 'TPO Analytics', icon: <BarChart3 className="w-4 h-4" /> },
  { to: '/admin/import', label: 'Import Roster', icon: <Upload className="w-4 h-4" /> },
  { to: '/admin/batches', label: 'Batches (A–E)', icon: <Layers className="w-4 h-4" /> },
  { to: '/admin/students', label: 'Students & CSV', icon: <Users className="w-4 h-4" /> },
  { to: '/admin/at-risk', label: 'At-Risk Radar', icon: <AlertTriangle className="w-4 h-4" /> },
  { to: '/admin/drives', label: 'Drives & Jobs', icon: <Calendar className="w-4 h-4" /> },
  { to: '/admin/reports', label: 'Reports & Export', icon: <FileText className="w-4 h-4" /> },
  { to: '/admin/trends', label: 'Market Trends', icon: <TrendingUp className="w-4 h-4" /> },
  { to: '/admin/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/admin/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

export const RECRUITER_NAV: NavItem[] = [
  { to: '/recruiter', label: 'Recruiter Hub', icon: <LayoutDashboard className="w-4 h-4" /> },
  { to: '/recruiter/company', label: 'Company Profile', icon: <Building2 className="w-4 h-4" /> },
  { to: '/recruiter/jobs', label: 'Post & Manage Jobs', icon: <Briefcase className="w-4 h-4" /> },
  { to: '/recruiter/candidates', label: 'AI Candidate Rank', icon: <Users className="w-4 h-4" /> },
  { to: '/recruiter/trends', label: 'Market Trends', icon: <TrendingUp className="w-4 h-4" /> },
  { to: '/recruiter/notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
  { to: '/recruiter/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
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
      userRole="student"
      unreadCount={unread}
      floatingWidget={<CareerChatbotWidget />}
    >
      <Outlet />
    </AppShell>
  );
};

export const AdminLayout: React.FC = () => {
  const { user } = useAuth();
  const unread = useUnreadCount();
  return (
    <AppShell
      navItems={ADMIN_NAV}
      roleLabel="TPO / Admin Cell"
      userName={user?.name || 'TPO Admin'}
      userRole="admin"
      unreadCount={unread}
    >
      <Outlet />
    </AppShell>
  );
};

export const RecruiterLayout: React.FC = () => {
  const { user } = useAuth();
  const unread = useUnreadCount();
  return (
    <AppShell
      navItems={RECRUITER_NAV}
      roleLabel="Recruiter Portal"
      userName={user?.name || 'Recruiter'}
      userRole="recruiter"
      unreadCount={unread}
    >
      <Outlet />
    </AppShell>
  );
};
