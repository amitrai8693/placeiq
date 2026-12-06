import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { Badge, Button, Card, EmptyState, Skeleton, StepItem, Stepper } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface ApplicationRecord {
  id: number;
  job_id: number;
  job_title: string;
  company_name: string;
  package_lpa: number;
  location: string;
  status: 'applied' | 'shortlisted' | 'interview' | 'selected' | 'rejected';
  match_score: number;
  remarks: string;
  interview_date?: string | null;
  applied_at: string;
  drive?: { id: number; drive_date: string; mode: string } | null;
}

const STAGES = ['applied', 'shortlisted', 'interview', 'selected'] as const;

function buildSteps(status: ApplicationRecord['status']): StepItem[] {
  if (status === 'rejected') {
    return [
      { id: 'applied', label: 'Applied', status: 'completed' },
      { id: 'outcome', label: 'Rejected', status: 'rejected' },
    ];
  }
  const activeIdx = STAGES.indexOf(status);
  return STAGES.map((stage, idx) => ({
    id: stage,
    label: stage.charAt(0).toUpperCase() + stage.slice(1),
    status:
      idx < activeIdx
        ? 'completed'
        : idx === activeIdx
        ? status === 'selected'
          ? 'completed'
          : 'current'
        : 'upcoming',
  }));
}

export const ApplicationsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const { data: apps = [], isLoading } = useQuery<ApplicationRecord[]>({
    queryKey: ['my-applications'],
    queryFn: () => apiFetch<ApplicationRecord[]>('/applications/me'),
  });

  const withdrawMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/applications/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-applications'] });
      qc.invalidateQueries({ queryKey: ['recommended-jobs'] });
      qc.invalidateQueries({ queryKey: ['notifications'] });
      showToast('Application withdrawn.', 'info');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Application Tracker</h1>
          <p className="text-sm text-muted mt-1">
            Live stage progression across all campus drives you applied to.
          </p>
        </div>
        <Badge variant="highlight">{apps.length} Applications</Badge>
      </div>

      {apps.length === 0 ? (
        <EmptyState
          title="No Applications Yet"
          description="Explore open drives in Jobs & Drives and submit a one-click application."
        />
      ) : (
        <div className="flex flex-col gap-4">
          {apps.map((app) => (
            <Card key={app.id} className="flex flex-col gap-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="text-xs font-display font-bold uppercase text-muted">
                    {app.company_name} · {app.location}
                  </div>
                  <h2 className="text-xl font-display font-extrabold">{app.job_title}</h2>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="highlight">{app.package_lpa} LPA</Badge>
                  <Badge variant="neutral">{app.match_score}% Match</Badge>
                  {app.drive && <Badge variant="accent">Drive: {app.drive.mode}</Badge>}
                  {app.status !== 'selected' && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => withdrawMut.mutate(app.id)}
                      icon={<Trash2 className="w-4 h-4 text-danger" />}
                    >
                      Withdraw
                    </Button>
                  )}
                </div>
              </div>

              <Stepper steps={buildSteps(app.status)} />

              {(app.remarks || app.interview_date) && (
                <div className="p-3 rounded-card bg-surface-warm nb-border text-xs">
                  {app.interview_date && (
                    <div>
                      <strong>Interview Scheduled:</strong>{' '}
                      {new Date(app.interview_date).toLocaleString()}
                    </div>
                  )}
                  {app.remarks && (
                    <div>
                      <strong>Recruiter Remarks:</strong> {app.remarks}
                    </div>
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
