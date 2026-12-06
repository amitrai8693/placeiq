import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { ExternalLink, Search } from 'lucide-react';
import { Badge, Card, EmptyState, Skeleton } from '../../components/ui';
import { AlumniPhoto } from '../../components/timscdr/SourceBadge';
import { apiFetch } from '../../lib/api';

interface SearchResult {
  jobs: Array<{ id: number; title: string; company: string; package_lpa: number }>;
  companies: Array<{ id: number; name: string; industry: string }>;
  alumni: Array<{ id: number; name: string; company: string; package_lpa: number }>;
  timscdr_alumni?: Array<{
    id: number;
    full_name: string;
    company: string;
    designation: string;
    batch_label: string;
    image_url?: string;
    source_url: string;
  }>;
  timscdr_recruiters?: Array<{
    id: number;
    company_name: string;
    confirmed_hires_count: number;
    source_url: string;
  }>;
  timscdr_sessions?: Array<{
    id: number;
    title: string;
    speaker_name: string;
    organization: string;
    academic_year: string;
    source_url: string;
  }>;
}

export const GlobalSearchPage: React.FC = () => {
  const [params] = useSearchParams();
  const q = params.get('q') || '';

  const { data, isLoading } = useQuery<SearchResult>({
    queryKey: ['global-search', q],
    queryFn: () => apiFetch<SearchResult>(`/common/search?q=${encodeURIComponent(q)}`),
  });

  if (isLoading || !data) return <Skeleton className="h-72 w-full" />;

  const tAlumni = data.timscdr_alumni || [];
  const tRecruiters = data.timscdr_recruiters || [];
  const tSessions = data.timscdr_sessions || [];

  const total =
    data.jobs.length +
    data.companies.length +
    data.alumni.length +
    tAlumni.length +
    tRecruiters.length +
    tSessions.length;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Search Results for “{q}”</h1>
          <p className="text-sm text-muted mt-1">
            {total} matching records across jobs, companies, TIMSCDR placements, alumni, and sessions.
          </p>
        </div>
        <Search className="w-6 h-6 text-accent" />
      </div>

      {total === 0 ? (
        <EmptyState title="No Matches Found" description="Try another keyword like Python, Capgemini, Devraj, or Mock Interview." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <Card>
            <h2 className="font-display font-extrabold text-lg mb-3">
              TIMSCDR Verified Recruiters ({tRecruiters.length})
            </h2>
            <div className="flex flex-col gap-2">
              {tRecruiters.map((r) => (
                <div key={r.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs flex justify-between items-center gap-2">
                  <div>
                    <div className="font-bold">{r.company_name}</div>
                    <a
                      href={r.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] text-accent hover:underline"
                    >
                      Source PDF <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>
                  <Badge variant="highlight">{r.confirmed_hires_count} hires</Badge>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="font-display font-extrabold text-lg mb-3">
              TIMSCDR Distinguished Alumni ({tAlumni.length})
            </h2>
            <div className="flex flex-col gap-2">
              {tAlumni.map((a) => (
                <div key={a.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs flex items-center gap-2.5">
                  <AlumniPhoto src={a.image_url} alt={a.full_name} sizeClass="w-10 h-10" />
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="font-bold flex items-center justify-between gap-2">
                      <span className="truncate">{a.full_name}</span>
                      <Badge variant="neutral">{a.batch_label}</Badge>
                    </div>
                    <div className="text-muted truncate">
                      {a.designation} @ {a.company}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="font-display font-extrabold text-lg mb-3">
              TIMSCDR Training &amp; Guest Sessions ({tSessions.length})
            </h2>
            <div className="flex flex-col gap-2">
              {tSessions.map((s) => (
                <div key={s.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs space-y-0.5">
                  <div className="font-bold">{s.title}</div>
                  <div className="text-muted">
                    {s.speaker_name} ({s.organization}) · AY {s.academic_year}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {data.jobs.length > 0 && (
            <Card>
              <h2 className="font-display font-extrabold text-lg mb-3">Jobs ({data.jobs.length})</h2>
              <div className="flex flex-col gap-2">
                {data.jobs.map((j) => (
                  <div key={j.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs">
                    <div className="font-bold">{j.title}</div>
                    <div className="text-muted">{j.company} · {j.package_lpa} LPA</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {data.companies.length > 0 && (
            <Card>
              <h2 className="font-display font-extrabold text-lg mb-3">Companies ({data.companies.length})</h2>
              <div className="flex flex-col gap-2">
                {data.companies.map((c) => (
                  <div key={c.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs">
                    <div className="font-bold">{c.name}</div>
                    <div className="text-muted">{c.industry}</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {data.alumni.length > 0 && (
            <Card>
              <h2 className="font-display font-extrabold text-lg mb-3">Portal Alumni Highlights ({data.alumni.length})</h2>
              <div className="flex flex-col gap-2">
                {data.alumni.map((a) => (
                  <div key={a.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs flex justify-between items-center">
                    <div>
                      <div className="font-bold">{a.name}</div>
                      <div className="text-muted">{a.company}</div>
                    </div>
                    <Badge variant="highlight">{a.package_lpa} LPA</Badge>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
};
