import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ArrowLeft, BellRing, Check, Layers, X } from 'lucide-react';
import { Badge, Button, Card, Skeleton, Table, Column } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface BatchSummary {
  division: string;
  program: string;
  year: string;
  total: number;
  activated: number;
  unactivated: number;
  profile_completed: number;
  avg_completeness: number;
}

interface BatchDetail {
  division: string;
  program: string;
  year: string;
  total: number;
  activated: number;
  unactivated: number;
  avg_completeness: number;
  students: Array<{
    user_id: number;
    roll_no: string;
    display_name: string;
    email: string | null;
    profile_claimed: boolean;
    is_active: boolean;
    cgpa: number;
    completeness_pct: number;
  }>;
}

interface ApprovalRow {
  id: number;
  student_id: number;
  roll_no: string;
  display_name: string;
  batch_division: string;
  requested_email: string;
  requested_phone: string;
  status: string;
  created_at: string;
}

export const AdminBatchesPage: React.FC = () => {
  const { division } = useParams<{ division?: string }>();
  const qc = useQueryClient();
  const { showToast } = useToast();

  const { data: batches = [], isLoading } = useQuery<BatchSummary[]>({
    queryKey: ['admin-batches'],
    queryFn: () => apiFetch<BatchSummary[]>('/admin/batches'),
  });

  const { data: detail, isLoading: detLoading } = useQuery<BatchDetail>({
    queryKey: ['admin-batch-detail', division],
    queryFn: () => apiFetch<BatchDetail>(`/admin/batches/${division}`),
    enabled: Boolean(division),
  });

  const { data: approvals = [] } = useQuery<ApprovalRow[]>({
    queryKey: ['admin-approvals'],
    queryFn: () => apiFetch<ApprovalRow[]>('/admin/approvals'),
  });

  const remindMut = useMutation({
    mutationFn: (div: string) =>
      apiFetch<{ division: string; reminded_count: number }>(`/admin/batches/${div}/remind`, {
        method: 'POST',
      }),
    onSuccess: (res) => {
      showToast(`Sent activation reminder to ${res.reminded_count} unactivated students in Batch ${res.division}.`, 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const decideMut = useMutation({
    mutationFn: ({ id, action }: { id: number; action: 'approve' | 'reject' }) =>
      apiFetch<{ id: number; status: string; approval_code?: string }>(`/admin/approvals/${id}/decide`, {
        method: 'POST',
        body: JSON.stringify({ action }),
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['admin-approvals'] });
      showToast(
        res.approval_code
          ? `Approved! One-time activation code: ${res.approval_code}`
          : `Request marked ${res.status}.`,
        'success'
      );
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  if (division) {
    if (detLoading || !detail) return <Skeleton className="h-96 w-full" />;
    const cols: Column<BatchDetail['students'][0]>[] = [
      { key: 'roll', header: 'Roll', sortable: true, sortValue: (r) => Number(r.roll_no) || 0, render: (r) => <span className="font-bold">{r.roll_no}</span> },
      { key: 'name', header: 'Display Name', sortable: true, sortValue: (r) => r.display_name, render: (r) => <span className="font-display font-bold">{r.display_name}</span> },
      {
        key: 'claimed',
        header: 'Activation',
        render: (r) => (
          <Badge variant={r.profile_claimed ? 'success' : 'warning'}>
            {r.profile_claimed ? 'Activated' : 'Unactivated'}
          </Badge>
        ),
      },
      { key: 'comp', header: 'Completeness', sortable: true, sortValue: (r) => r.completeness_pct, render: (r) => <span>{r.completeness_pct}%</span> },
      { key: 'cgpa', header: 'CGPA', render: (r) => <span>{r.cgpa ? r.cgpa.toFixed(2) : '-'}</span> },
    ];
    return (
      <div className="flex flex-col gap-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Link to="/admin/batches" className="inline-flex items-center gap-1.5 text-xs font-display font-bold text-accent mb-1 hover:underline">
              <ArrowLeft className="w-3.5 h-3.5" /> All Batches
            </Link>
            <h1 className="text-3xl font-display font-extrabold">
              {detail.program} {detail.year} — Batch {detail.division}
            </h1>
            <p className="text-sm text-muted">
              {detail.total} Students · {detail.activated} Activated · {detail.unactivated} Unactivated · Avg Completeness {detail.avg_completeness}%
            </p>
          </div>
          <Button
            variant="primary"
            loading={remindMut.isPending}
            onClick={() => remindMut.mutate(detail.division)}
            icon={<BellRing className="w-4 h-4" />}
          >
            Remind Unactivated Students ({detail.unactivated})
          </Button>
        </div>

        <Table data={detail.students} columns={cols} keyExtractor={(r) => r.user_id} pageSize={15} />
      </div>
    );
  }

  if (isLoading) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">MCA FY Batch Dashboard (A–E)</h1>
          <p className="text-sm text-muted mt-1">
            Compare cohort activation, profile completeness, and manage manual TPO approval requests.
          </p>
        </div>
        <Badge variant="highlight">5 Divisions · AY 2026-27</Badge>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {batches.map((b) => (
          <Link key={b.division} to={`/admin/batches/${b.division}`}>
            <Card interactive className="flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <span className="font-display font-extrabold text-xl">Batch {b.division}</span>
                <Badge variant="highlight">{b.total}</Badge>
              </div>
              <div className="text-xs text-muted">
                Activated: <strong>{b.activated}</strong> / {b.total}
              </div>
              <div className="text-xs text-muted">
                Completed (80%+): <strong>{b.profile_completed}</strong>
              </div>
              <div className="text-xs font-bold text-accent">Avg Readiness: {b.avg_completeness}%</div>
            </Card>
          </Link>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-6">
          <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
            <Layers className="w-5 h-5 text-accent" /> Batch Activation &amp; Completion Comparison
          </h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={batches}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="division" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="total" name="Total" fill="#EBE4D4" stroke="#111111" strokeWidth={1.5} />
                <Bar dataKey="activated" name="Activated" fill="#FFE04D" stroke="#111111" strokeWidth={1.5} />
                <Bar dataKey="profile_completed" name="Profile Completed" fill="#C8173F" stroke="#111111" strokeWidth={1.5} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-6">
          <h2 className="text-lg font-display font-extrabold mb-3">TPO Manual Activation Approval Queue</h2>
          {approvals.length === 0 ? (
            <p className="text-sm text-muted">No manual approval requests right now.</p>
          ) : (
            <div className="flex flex-col gap-3 max-h-72 overflow-y-auto">
              {approvals.map((req) => (
                <div key={req.id} className="p-3 rounded-card bg-surface-warm nb-border flex items-center justify-between gap-2">
                  <div className="text-xs">
                    <div className="font-display font-bold">
                      Roll {req.roll_no} (Batch {req.batch_division}) — {req.display_name}
                    </div>
                    <div className="text-muted">
                      {req.requested_email} · {req.requested_phone}
                    </div>
                  </div>
                  {req.status === 'pending' ? (
                    <div className="flex gap-1.5">
                      <Button
                        size="sm"
                        variant="highlight"
                        onClick={() => decideMut.mutate({ id: req.id, action: 'approve' })}
                        icon={<Check className="w-3.5 h-3.5" />}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => decideMut.mutate({ id: req.id, action: 'reject' })}
                        icon={<X className="w-3.5 h-3.5" />}
                      >
                        Reject
                      </Button>
                    </div>
                  ) : (
                    <Badge variant={req.status === 'approved' ? 'success' : 'danger'}>
                      {req.status.toUpperCase()}
                    </Badge>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <h2 className="text-lg font-display font-extrabold mb-3">Batch Comparison Table</h2>
        <Table
          data={batches}
          keyExtractor={(b) => b.division}
          pageSize={5}
          columns={[
            {
              key: 'division',
              header: 'Batch',
              sortable: true,
              sortValue: (b) => b.division,
              render: (b) => (
                <Link to={`/admin/batches/${b.division}`} className="font-display font-extrabold text-accent hover:underline">
                  MCA {b.year} — Batch {b.division}
                </Link>
              ),
            },
            { key: 'total', header: 'Total', sortable: true, sortValue: (b) => b.total, render: (b) => b.total },
            { key: 'activated', header: 'Activated', sortable: true, sortValue: (b) => b.activated, render: (b) => b.activated },
            {
              key: 'profile_completed',
              header: 'Profile Completed (80%+)',
              sortable: true,
              sortValue: (b) => b.profile_completed,
              render: (b) => b.profile_completed,
            },
            {
              key: 'avg_completeness',
              header: 'Avg Completeness',
              sortable: true,
              sortValue: (b) => b.avg_completeness,
              render: (b) => `${b.avg_completeness}%`,
            },
          ]}
        />
      </Card>
    </div>
  );
};
