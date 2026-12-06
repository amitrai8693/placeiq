import React, { Component, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AccessibilityProvider } from './context/AccessibilityContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider } from './context/AuthContext';
import { ProtectedRoute } from './routes/ProtectedRoute';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { AcceptInvitePage } from './pages/AcceptInvitePage';
import { UnauthorizedPage } from './pages/UnauthorizedPage';
import { AdminPanelLayout, StudentLayout, TpoLayout } from './pages/RoleLayouts';
import { StudentOverviewPage } from './pages/student/StudentOverviewPage';
import { ProfilePage } from './pages/student/ProfilePage';
import { ResumeBuilderPage } from './pages/student/ResumeBuilderPage';
import { ResumeAnalyzerPage } from './pages/student/ResumeAnalyzerPage';
import { PredictionPage } from './pages/student/PredictionPage';
import { SkillGapPage } from './pages/student/SkillGapPage';
import { RoadmapPage } from './pages/student/RoadmapPage';
import { JobsPage } from './pages/student/JobsPage';
import { ApplicationsPage } from './pages/student/ApplicationsPage';
import { PracticeZonePage } from './pages/student/PracticeZonePage';
import { MockInterviewPage } from './pages/student/MockInterviewPage';
import { AdminDashboardPage } from './pages/admin/AdminDashboardPage';
import { AdminStudentsPage } from './pages/admin/AdminStudentsPage';
import { AdminImportPage } from './pages/admin/AdminImportPage';
import { AdminBatchesPage } from './pages/admin/AdminBatchesPage';
import { AdminAtRiskPage } from './pages/admin/AdminAtRiskPage';
import { AdminDrivesPage } from './pages/admin/AdminDrivesPage';
import { AdminReportsPage } from './pages/admin/AdminReportsPage';
import { AdminPanelPage } from './pages/admin/AdminPanelPage';
import { NotificationsPage } from './pages/common/NotificationsPage';
import { AlumniStoriesPage } from './pages/common/AlumniStoriesPage';
import { TimscdrAboutPlacementPage } from './pages/common/TimscdrAboutPlacementPage';
import { TimscdrPlacementPage } from './pages/common/TimscdrPlacementPage';
import { TimscdrActivitiesPage } from './pages/common/TimscdrActivitiesPage';
import { TimscdrSyncPage } from './pages/common/TimscdrSyncPage';
import { MarketTrendsPage } from './pages/common/MarketTrendsPage';
import { GlobalSearchPage } from './pages/common/GlobalSearchPage';
import { SettingsPage } from './pages/common/SettingsPage';

class ErrorBoundary extends Component<{ children: React.ReactNode }, { hasError: boolean; message: string }> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: '' };
  }
  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error.message };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center p-6 text-ink">
          <div className="max-w-md w-full p-6 rounded-panel bg-surface nb-border nb-shadow-md">
            <h1 className="text-2xl font-display font-extrabold text-accent">Something went wrong</h1>
            <p className="text-sm text-muted mt-2">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 px-4 py-2 rounded-[14px] bg-highlight text-[#111111] font-display font-bold nb-interactive"
            >
              Reload PlaceIQ
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <AccessibilityProvider>
          <ToastProvider>
            <AuthProvider>
              <BrowserRouter>
                <Suspense
                  fallback={
                    <div className="min-h-screen flex items-center justify-center text-ink font-display font-bold">
                      Loading...
                    </div>
                  }
                >
                  <Routes>
                    <Route path="/" element={<LandingPage />} />
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/register" element={<RegisterPage />} />
                    <Route path="/accept-invite" element={<AcceptInvitePage />} />
                    <Route path="/403" element={<UnauthorizedPage />} />

                    <Route
                      path="/dashboard"
                      element={
                        <ProtectedRoute allowedRoles={['STUDENT']}>
                          <StudentLayout />
                        </ProtectedRoute>
                      }
                    >
                      <Route index element={<StudentOverviewPage />} />
                    </Route>

                    <Route
                      path="/student/*"
                      element={
                        <ProtectedRoute allowedRoles={['STUDENT']}>
                          <StudentLayout />
                        </ProtectedRoute>
                      }
                    >
                      <Route index element={<StudentOverviewPage />} />
                      <Route path="profile" element={<ProfilePage />} />
                      <Route path="resume-builder" element={<ResumeBuilderPage />} />
                      <Route path="resume-analyzer" element={<ResumeAnalyzerPage />} />
                      <Route path="prediction" element={<PredictionPage />} />
                      <Route path="skill-gap" element={<SkillGapPage />} />
                      <Route path="roadmap" element={<RoadmapPage />} />
                      <Route path="jobs" element={<JobsPage />} />
                      <Route path="applications" element={<ApplicationsPage />} />
                      <Route path="practice" element={<PracticeZonePage />} />
                      <Route path="mock-interview" element={<MockInterviewPage />} />
                      <Route path="trends" element={<MarketTrendsPage />} />
                      <Route path="timscdr-about-placement" element={<TimscdrAboutPlacementPage />} />
                      <Route path="timscdr-placements" element={<TimscdrPlacementPage />} />
                      <Route path="alumni" element={<AlumniStoriesPage />} />
                      <Route path="timscdr-activities" element={<TimscdrActivitiesPage />} />
                      <Route path="notifications" element={<NotificationsPage />} />
                      <Route path="search" element={<GlobalSearchPage />} />
                      <Route path="settings" element={<SettingsPage />} />
                      <Route path="*" element={<Navigate to="/dashboard" replace />} />
                    </Route>

                    <Route
                      path="/tpo/*"
                      element={
                        <ProtectedRoute allowedRoles={['TPO', 'ADMIN']}>
                          <TpoLayout />
                        </ProtectedRoute>
                      }
                    >
                      <Route index element={<AdminDashboardPage />} />
                      <Route path="import" element={<AdminImportPage />} />
                      <Route path="batches" element={<AdminBatchesPage />} />
                      <Route path="batches/:division" element={<AdminBatchesPage />} />
                      <Route path="students" element={<AdminStudentsPage />} />
                      <Route path="at-risk" element={<AdminAtRiskPage />} />
                      <Route path="drives" element={<AdminDrivesPage />} />
                      <Route path="reports" element={<AdminReportsPage />} />
                      <Route path="trends" element={<MarketTrendsPage />} />
                      <Route path="timscdr-about-placement" element={<TimscdrAboutPlacementPage />} />
                      <Route path="timscdr-placements" element={<TimscdrPlacementPage />} />
                      <Route path="alumni" element={<AlumniStoriesPage />} />
                      <Route path="timscdr-activities" element={<TimscdrActivitiesPage />} />
                      <Route path="timscdr-sync" element={<TimscdrSyncPage />} />
                      <Route path="notifications" element={<NotificationsPage />} />
                      <Route path="search" element={<GlobalSearchPage />} />
                      <Route path="settings" element={<SettingsPage />} />
                      <Route path="*" element={<Navigate to="/tpo" replace />} />
                    </Route>

                    <Route
                      path="/admin-panel/*"
                      element={
                        <ProtectedRoute allowedRoles={['ADMIN']}>
                          <AdminPanelLayout />
                        </ProtectedRoute>
                      }
                    >
                      <Route index element={<AdminPanelPage />} />
                      <Route path="timscdr-about-placement" element={<TimscdrAboutPlacementPage />} />
                      <Route path="timscdr-placements" element={<TimscdrPlacementPage />} />
                      <Route path="timscdr-sync" element={<TimscdrSyncPage />} />
                      <Route path="notifications" element={<NotificationsPage />} />
                      <Route path="search" element={<GlobalSearchPage />} />
                      <Route path="settings" element={<SettingsPage />} />
                      <Route path="*" element={<Navigate to="/admin-panel" replace />} />
                    </Route>

                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Suspense>
              </BrowserRouter>
            </AuthProvider>
          </ToastProvider>
        </AccessibilityProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
};

export default App;
