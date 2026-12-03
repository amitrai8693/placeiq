import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { TrendingUp } from 'lucide-react';
import { Badge, Card, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface MarketTrendsData {
  total_open_jobs: number;
  top_skills: Array<{ skill: string; demand_count: number; avg_package_lpa: number }>;
}

export const MarketTrendsPage: React.FC = () => {
  const { data, isLoading } = useQuery<MarketTrendsData>({
    queryKey: ['market-trends'],
    queryFn: () => apiFetch<MarketTrendsData>('/common/market-trends'),
  });

  if (isLoading || !data) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Campus Market Trends</h1>
          <p className="text-sm text-muted mt-1">
            Most demanded technical skills and average compensation across {data.total_open_jobs} open campus roles.
          </p>
        </div>
        <Badge variant="highlight">Live Job Market</Badge>
      </div>

      <Card>
        <h2 className="text-lg font-display font-extrabold mb-4 flex items-center gap-2">
          <TrendingUp className="w-5 h-5 text-accent" /> Top Demanded Skills Across Open Drives
        </h2>
        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.top_skills} layout="vertical" margin={{ left: 45, right: 20 }}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
              <XAxis type="number" />
              <YAxis type="category" dataKey="skill" width={160} tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="demand_count" name="Open Jobs Requiring Skill" fill="#C8173F" stroke="#111111" strokeWidth={1.5} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {data.top_skills.slice(0, 8).map((s) => (
          <Card key={s.skill} warm className="flex flex-col gap-1">
            <div className="font-display font-extrabold text-base">{s.skill}</div>
            <div className="text-xs text-muted">{s.demand_count} open jobs</div>
            <Badge variant="highlight" className="w-fit mt-1">
              Avg {s.avg_package_lpa} LPA
            </Badge>
          </Card>
        ))}
      </div>
    </div>
  );
};
