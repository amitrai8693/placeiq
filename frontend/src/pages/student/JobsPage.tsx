import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Briefcase, CheckCircle2, MapPin, Sparkles, XCircle } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  Chip,
  EmptyState,
  SearchBar,
  Skeleton,
} from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface RecommendedJob {
  id: number;
  title: string;
  description: string;
  required_skills: string[];
  package_lpa: number;
  location: string;
  job_type: string;
  min_cgpa: number;
  max_backlogs: number;
  allowed_branches: string[];
  deadline: string;
  company: { id: number; name: string; industry: string; website: string };
  drive?: { id: number; drive_date: string; mode: string; rounds: string[] } | null;
  applied_status?: string | null;
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  why_matches: string;
  eligibility: {
    eligible: boolean;
    rules: Array<{ rule: string; passed: boolean; actual: string }>;
  };
}

export const JobsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [search, setSearch] = useState('');
  const [onlyEligible, setOnlyEligible] = useState(false);

  const { data: jobs = [], isLoading } = useQuery<RecommendedJob[]>({
    queryKey: ['recommended-jobs', search, onlyEligible],
    queryFn: () =>
      apiFetch<RecommendedJob[]>(
        `/jobs/recommended?q=${encodeURIComponent(search)}&only_eligible=${onlyEligible}`
      ),
  });

  const applyMut = useMutation({
    mutationFn: (jobId: number) =>
      apiFetch('/applications', {
        method: 'POST',
        body: JSON.stringify({ job_id: jobId }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['recommended-jobs'] });
      qc.invalidateQueries({ queryKey: ['my-applications'] });
      qc.invalidateQueries({ queryKey: ['notifications'] });
      showToast('Application submitted successfully!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Recommended Jobs & Drives</h1>
          <p className="text-sm text-muted mt-1">
            AI-ranked opportunities with per-rule eligibility checks and one-click campus apply.
          </p>
        </div>
        <Badge variant="highlight">{jobs.length} Open Roles</Badge>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1 min-w-[240px] max-w-md">
          <SearchBar
            value={search}
            onChange={setSearch}
            placeholder="Filter by role, company, or skill..."
          />
        </div>
        <Chip active={onlyEligible} onClick={() => setOnlyEligible((v) => !v)}>
          {onlyEligible ? 'Showing Eligible Only' : 'Show Eligible Only'}
        </Chip>
      </div>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : jobs.length === 0 ? (
        <EmptyState
          title="No Matching Jobs"
          description="Try clearing your search or turning off the Eligible Only filter."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {jobs.map((job) => (
            <Card key={job.id} className="flex flex-col justify-between gap-4">
              <div className="flex flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-xs font-display font-bold uppercase text-muted">
                      {job.company.name} · {job.company.industry}
                    </div>
                    <h2 className="text-xl font-display font-extrabold mt-0.5">{job.title}</h2>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <Badge variant="highlight">{job.package_lpa} LPA</Badge>
                    <Badge variant={job.match_score >= 70 ? 'success' : 'neutral'}>
                      <Sparkles className="w-3 h-3" /> {job.match_score}% Match
                    </Badge>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs text-muted font-semibold">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" /> {job.location}
                  </span>
                  <span>·</span>
                  <span>{job.job_type}</span>
                  {job.drive && (
                    <>
                      <span>·</span>
                      <Badge variant="accent">Drive: {job.drive.mode}</Badge>
                    </>
                  )}
                </div>

                <p className="text-xs text-muted">{job.why_matches}</p>

                <div className="flex flex-wrap gap-1.5">
                  {job.required_skills.slice(0, 7).map((sk) => {
                    const matched = job.matched_skills.includes(sk);
                    return (
                      <Badge key={sk} variant={matched ? 'success' : 'neutral'}>
                        {sk}
                      </Badge>
                    );
                  })}
                </div>

                {/* Per-rule Eligibility Matrix */}
                <div className="p-3 rounded-card bg-surface-warm nb-border grid grid-cols-2 gap-2">
                  {job.eligibility.rules.map((r) => (
                    <div key={r.rule} className="flex items-center gap-1.5 text-xs">
                      {r.passed ? (
                        <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                      ) : (
                        <XCircle className="w-4 h-4 text-danger shrink-0" />
                      )}
                      <span className="truncate font-semibold" title={`${r.rule} (You: ${r.actual})`}>
                        {r.rule}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 pt-2 border-t-2 border-ink/15">
                <span className="text-xs font-semibold text-muted">
                  Deadline: {new Date(job.deadline).toLocaleDateString()}
                </span>
                {job.applied_status ? (
                  <Badge variant="success">Status: {job.applied_status.toUpperCase()}</Badge>
                ) : (
                  <Button
                    variant={job.eligibility.eligible ? 'primary' : 'secondary'}
                    size="sm"
                    disabled={!job.eligibility.eligible || applyMut.isPending}
                    onClick={() => applyMut.mutate(job.id)}
                    icon={<Briefcase className="w-4 h-4" />}
                  >
                    {job.eligibility.eligible ? 'One-Click Apply' : 'Ineligible'}
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
