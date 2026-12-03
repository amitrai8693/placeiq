import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Briefcase, Building2, Sparkles, Users } from 'lucide-react';
import { Badge, Button, Card, Skeleton, StatCard } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface CompanyInfo {
  id: number;
  name: string;
  industry: string;
  website: string;
  description: string;
  jobs_count: number;
  applications_count: number;
}

interface RecruiterJob {
  id: number;
  title: string;
  package_lpa: number;
  location: string;
  status: string;
  applications_count: number;
  shortlisted_count: number;
}

export const RecruiterHubPage: React.FC = () => {
  const { data: company, isLoading } = useQuery<CompanyInfo>({
    queryKey: ['recruiter-company'],
    queryFn: () => apiFetch<CompanyInfo>('/recruiter/company'),
  });

  const { data: jobs = [] } = useQuery<RecruiterJob[]>({
    queryKey: ['recruiter-jobs'],
    queryFn: () => apiFetch<RecruiterJob[]>('/recruiter/jobs'),
  });

  if (isLoading || !company) return <Skeleton className="h-96 w-full" />;

  const shortlistedTotal = jobs.reduce((acc, j) => acc + j.shortlisted_count, 0);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">{company.name} — Recruiter Hub</h1>
          <p className="text-sm text-muted mt-1">{company.industry} · {company.description}</p>
        </div>
        <Link to="/recruiter/jobs">
          <Button variant="primary" icon={<Briefcase className="w-4 h-4" />}>
            Post New Job
          </Button>
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Posted Roles" value={company.jobs_count} delta="Active" highlight icon={<Briefcase className="w-4 h-4" />} />
        <StatCard label="Total Applicants" value={company.applications_count} delta="Campus Pool" icon={<Users className="w-4 h-4" />} />
        <StatCard label="Shortlisted / Offers" value={shortlistedTotal} delta="In Pipeline" accent icon={<Sparkles className="w-4 h-4" />} />
        <StatCard label="Company Profile" value="Verified" delta={company.industry} icon={<Building2 className="w-4 h-4" />} />
      </div>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-display font-extrabold">Your Active Job Postings</h2>
          <Link to="/recruiter/candidates">
            <Button size="sm" variant="highlight">
              View AI-Ranked Candidates
            </Button>
          </Link>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((j) => (
            <div key={j.id} className="p-4 rounded-card bg-surface-warm nb-border flex flex-col gap-2">
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-display font-extrabold text-base">{j.title}</h3>
                <Badge variant="highlight">{j.package_lpa} LPA</Badge>
              </div>
              <div className="text-xs text-muted">
                {j.location} · {j.applications_count} applicants · {j.shortlisted_count} shortlisted
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
