import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Briefcase, Gauge, Lock, Sparkles, UserCheck } from 'lucide-react';
import { Badge, Skeleton, StatCard } from '../../components/ui';
import { MeetOurAlumniShowcase } from '../../components/timscdr/MeetOurAlumniShowcase';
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

      <MeetOurAlumniShowcase />
    </div>
  );
};
