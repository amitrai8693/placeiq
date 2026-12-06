import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Briefcase, FileSearch, Gauge, Lock, Map, Sparkles, UserCheck } from 'lucide-react';
import { Badge, Button, Card, ProgressRing, Skeleton, StatCard } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { StudentProfile } from '../../types/student';

export const StudentOverviewPage: React.FC = () => {
  const { data: profile, isLoading: pLoad } = useQuery<StudentProfile>({
    queryKey: ['student-profile'],
    queryFn: () => apiFetch<StudentProfile>('/students/me'),
  });

  const { data: pred } = useQuery<{
    locked?: boolean;
    probability: number | null;
    risk_level: string;
    predicted_package_band: string;
  }>({
    queryKey: ['student-prediction'],
    queryFn: () => apiFetch('/predictions/me'),
  });

  const { data: announcements = [] } = useQuery<Array<{ id: number; title: string; body: string; category: string }>>({
    queryKey: ['announcements'],
    queryFn: () => apiFetch('/tpo/announcements'),
  });

  const { data: applications = [] } = useQuery<Array<{ id: number; job_id: number; status: string }>>({
    queryKey: ['my-applications'],
    queryFn: () => apiFetch('/applications/me'),
  });

  const { data: jobs = [] } = useQuery<Array<{ id: number; applied_status?: string | null }>>({
    queryKey: ['recommended-jobs', '', false],
    queryFn: () => apiFetch('/jobs/recommended?q=&only_eligible=false'),
  });

  if (pLoad || !profile) return <Skeleton className="h-96 w-full" />;

  const isLocked = Boolean(pred?.locked) || !profile.completeness.ml_unlocked;
  const cohortBadge = `${profile.program} ${profile.year} - Batch ${profile.batch_division} - Roll ${profile.roll_no}`;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-2 mb-1">
            <Badge variant="neutral">{cohortBadge}</Badge>
            <Badge variant="highlight">AY {profile.academic_year}</Badge>
          </div>
          <h1 className="text-3xl font-display font-extrabold">Welcome, {profile.display_name || profile.name}</h1>
          <p className="text-sm text-muted mt-1">
            Target Role: <strong>{profile.target_role}</strong>
          </p>
        </div>
        <Badge variant="highlight">CGPA {profile.cgpa.toFixed(2)}</Badge>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Placement Prob."
          value={isLocked ? 'Locked' : `${pred?.probability ?? 0}%`}
          delta={isLocked ? 'Fill Profile' : pred ? `${pred.risk_level} Risk` : 'Calculating'}
          highlight
          icon={isLocked ? <Lock className="w-4 h-4" /> : <Gauge className="w-4 h-4" />}
        />
        <StatCard
          label="Profile Ready"
          value={`${profile.completeness.percentage}%`}
          delta={`${profile.skills.length} Skills`}
          icon={<UserCheck className="w-4 h-4" />}
        />
        <StatCard
          label="Est. Package Band"
          value={isLocked ? 'Locked' : pred?.predicted_package_band || 'TBD'}
          delta="Placement Prediction"
          accent
          icon={<Sparkles className="w-4 h-4" />}
        />
        <StatCard
          label="Jobs and Drives"
          value={applications.length}
          delta={`Applied · ${jobs.length} Open`}
          icon={<Briefcase className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card warm className="lg:col-span-5 flex flex-col items-center justify-center text-center gap-4">
          {isLocked ? (
            <>
              <div className="w-16 h-16 rounded-[18px] bg-surface nb-border nb-shadow-sm flex items-center justify-center">
                <Lock className="w-8 h-8 text-accent" />
              </div>
              <div>
                <h2 className="font-display font-extrabold text-lg">Placement Prediction Locked</h2>
                <p className="text-xs text-muted mt-1 max-w-xs">
                  Add CGPA, 10th/12th marks, and at least 3 skills in Profile to unlock placement predictions.
                </p>
              </div>
              <Link to="/student/profile">
                <Button size="sm" variant="primary" icon={<UserCheck className="w-4 h-4" />}>
                  Complete Profile Now
                </Button>
              </Link>
            </>
          ) : (
            <>
              <ProgressRing value={pred?.probability ?? 0} size={136} label="Readiness" />
              <div className="flex flex-wrap justify-center gap-2">
                <Link to="/student/prediction">
                  <Button size="sm" variant="primary" icon={<Gauge className="w-4 h-4" />}>
                    Placement Prediction
                  </Button>
                </Link>
                <Link to="/student/resume-analyzer">
                  <Button size="sm" variant="secondary" icon={<FileSearch className="w-4 h-4" />}>
                    Scan Resume
                  </Button>
                </Link>
                <Link to="/student/roadmap">
                  <Button size="sm" variant="highlight" icon={<Map className="w-4 h-4" />}>
                    My Roadmap
                  </Button>
                </Link>
              </div>
            </>
          )}
        </Card>

        <Card className="lg:col-span-7">
          <h2 className="text-lg font-display font-extrabold mb-3">Campus Placement Announcements</h2>
          <div className="flex flex-col gap-3">
            {announcements.slice(0, 4).map((a) => (
              <div key={a.id} className="p-3.5 rounded-card bg-surface-warm nb-border">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display font-bold text-sm">{a.title}</span>
                  <Badge variant="highlight">{a.category}</Badge>
                </div>
                <p className="text-xs text-muted mt-1">{a.body}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
