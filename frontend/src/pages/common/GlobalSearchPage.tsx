import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { Badge, Card, EmptyState, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface SearchResult {
  jobs: Array<{ id: number; title: string; company: string; package_lpa: number }>;
  companies: Array<{ id: number; name: string; industry: string }>;
  alumni: Array<{ id: number; name: string; company: string; package_lpa: number }>;
}

export const GlobalSearchPage: React.FC = () => {
  const [params] = useSearchParams();
  const q = params.get('q') || '';

  const { data, isLoading } = useQuery<SearchResult>({
    queryKey: ['global-search', q],
    queryFn: () => apiFetch<SearchResult>(`/common/search?q=${encodeURIComponent(q)}`),
  });

  if (isLoading || !data) return <Skeleton className="h-72 w-full" />;

  const total = data.jobs.length + data.companies.length + data.alumni.length;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Search Results for “{q}”</h1>
          <p className="text-sm text-muted mt-1">{total} matching records across jobs, companies, and alumni.</p>
        </div>
        <Search className="w-6 h-6 text-accent" />
      </div>

      {total === 0 ? (
        <EmptyState title="No Matches Found" description="Try another keyword like Python, TechCorp, or SDE." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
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
          <Card>
            <h2 className="font-display font-extrabold text-lg mb-3">Alumni ({data.alumni.length})</h2>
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
        </div>
      )}
    </div>
  );
};
