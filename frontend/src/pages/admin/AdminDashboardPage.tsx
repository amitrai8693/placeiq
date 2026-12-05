import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Award, Briefcase, RefreshCw, TrendingUp, Users } from 'lucide-react';
import { Badge, Button, Card, Select, Skeleton, StatCard } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface AdminAnalytics {
  kpis: {
    total_students: number;
    placed_students: number;
    placed_pct: number;
    avg_package_lpa: number;
    highest_package_lpa: number;
    open_jobs: number;
    active_drives: number;
    high_risk_students: number;
  };
  branch_wise: Array<{ branch: string; total: number; placed: number; placed_pct: number; avg_package: number }>;
  company_wise: Array<{ company: string; hires: number; avg_package: number }>;
  funnel: Array<{ stage: string; count: number }>;
  monthly_trend: Array<{ month: string; applications: number; offers: number }>;
}

export const AdminDashboardPage: React.FC = () => {
  const [batchFilter, setBatchFilter] = useState('');
  const { data, isLoading, refetch, isFetching } = useQuery<AdminAnalytics>({
    queryKey: ['admin-analytics', batchFilter],
    queryFn: () =>
      apiFetch<AdminAnalytics>(batchFilter ? `/admin/analytics?batch=${batchFilter}` : '/admin/analytics'),
  });

  if (isLoading || !data) {
    return (
      <div className="flex flex-col gap-5">
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">TPO Placement Analytics</h1>
          <p className="text-sm text-muted mt-1">
            Live campus-wide cohort performance, company hiring, and conversion funnel (5-min cached).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <div className="w-40">
            <Select
              aria-label="Filter by batch"
              value={batchFilter}
              onChange={(e) => setBatchFilter(e.target.value)}
              options={[
                { value: '', label: 'All Batches' },
                ...['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` })),
              ]}
            />
          </div>
          <Button
            variant="secondary"
            size="sm"
            loading={isFetching}
            onClick={() => refetch()}
            icon={<RefreshCw className="w-4 h-4" />}
          >
            Refresh Metrics
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Students"
          value={data.kpis.total_students}
          delta={`${data.kpis.placed_students} Placed`}
          deltaTone="positive"
          icon={<Users className="w-4 h-4" />}
        />
        <StatCard
          label="Placement Rate"
          value={`${data.kpis.placed_pct}%`}
          delta="Live DB"
          highlight
          icon={<TrendingUp className="w-4 h-4" />}
        />
        <StatCard
          label="Avg / Highest LPA"
          value={`${data.kpis.avg_package_lpa} / ${data.kpis.highest_package_lpa}`}
          delta="LPA"
          icon={<Award className="w-4 h-4" />}
        />
        <StatCard
          label="High-Risk Students"
          value={data.kpis.high_risk_students}
          delta={`${data.kpis.active_drives} Drives`}
          accent
          icon={<AlertTriangle className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-display font-extrabold">Branch-Wise Placement</h2>
            <Badge variant="highlight">By Department</Badge>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.branch_wise}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="branch" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="total" name="Total Students" fill="#EBE4D4" stroke="#111111" strokeWidth={2} />
                <Bar dataKey="placed" name="Placed" fill="#C8173F" stroke="#111111" strokeWidth={2} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-display font-extrabold">Recruitment Funnel</h2>
            <Badge variant="neutral">Applied → Selected</Badge>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.funnel}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="stage" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" name="Candidates" fill="#FFE04D" stroke="#111111" strokeWidth={2} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-display font-extrabold">Top Hiring Companies</h2>
            <Briefcase className="w-4 h-4 text-accent" />
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.company_wise} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis type="number" />
                <YAxis type="category" dataKey="company" width={135} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="hires" name="Hires" fill="#C8173F" stroke="#111111" strokeWidth={1.5} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="text-lg font-display font-extrabold mb-3">Monthly Drive Activity Trend</h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="month" />
                <YAxis />
                <Tooltip />
                <Line type="monotone" dataKey="applications" name="Applications" stroke="#111111" strokeWidth={3} />
                <Line type="monotone" dataKey="offers" name="Offers Selected" stroke="#C8173F" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
};
