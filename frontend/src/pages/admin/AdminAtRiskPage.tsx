import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { BellRing, Cpu } from 'lucide-react';
import { Badge, Button, Card, Input, Select, Skeleton, Table, Column } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface AtRiskStudent {
  user_id: number;
  name: string;
  email: string;
  roll_no: string;
  branch: string;
  cgpa: number;
  backlogs: number;
  probability: number;
  risk_level: string;
  interventions: string[];
}

export const AdminAtRiskPage: React.FC = () => {
  const { showToast } = useToast();
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [batchFilter, setBatchFilter] = useState('');
  const [nudgeMessage, setNudgeMessage] = useState(
    'Please schedule a 1-on-1 TPO mentorship session and complete 2 DSA practice quizzes this week.'
  );

  const { data: students = [], isLoading, refetch } = useQuery<AtRiskStudent[]>({
    queryKey: ['admin-at-risk', batchFilter],
    queryFn: () =>
      apiFetch<AtRiskStudent[]>(batchFilter ? `/admin/at-risk?batch=${batchFilter}` : '/admin/at-risk'),
  });

  const nudgeMut = useMutation({
    mutationFn: () =>
      apiFetch<{ notified_count: number }>('/admin/nudge', {
        method: 'POST',
        body: JSON.stringify({
          student_ids: selectedIds.length > 0 ? selectedIds : students.slice(0, 15).map((s) => s.user_id),
          title: 'Placement Readiness Action Required',
          message: nudgeMessage,
        }),
      }),
    onSuccess: (res) => {
      showToast(`Sent readiness nudge to ${res.notified_count} students!`, 'success');
      setSelectedIds([]);
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const retrainMut = useMutation({
    mutationFn: () => apiFetch('/predictions/retrain', { method: 'POST' }),
    onSuccess: () => {
      refetch();
      showToast('ML model retrained & all student risk tiers updated!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const columns: Column<AtRiskStudent>[] = [
    {
      key: 'select',
      header: 'Pick',
      render: (r) => (
        <input
          type="checkbox"
          checked={selectedIds.includes(r.user_id)}
          onChange={() => toggleSelect(r.user_id)}
          aria-label={`Select ${r.name}`}
          className="w-4 h-4 accent-[#C8173F]"
        />
      ),
    },
    {
      key: 'name',
      header: 'Student',
      sortable: true,
      sortValue: (r) => r.name,
      render: (r) => (
        <div>
          <div className="font-display font-bold">{r.name}</div>
          <div className="text-xs text-muted">
            {r.roll_no} · {r.branch}
          </div>
        </div>
      ),
    },
    {
      key: 'cgpa',
      header: 'CGPA / Backlogs',
      sortable: true,
      sortValue: (r) => r.cgpa,
      render: (r) => (
        <span className="text-xs font-bold">
          {r.cgpa.toFixed(2)} CGPA · {r.backlogs} BL
        </span>
      ),
    },
    {
      key: 'prob',
      header: 'ML Probability',
      sortable: true,
      sortValue: (r) => r.probability,
      render: (r) => (
        <div className="flex items-center gap-2">
          <span className="font-display font-extrabold">{r.probability}%</span>
          <Badge variant={r.risk_level === 'High' ? 'danger' : 'warning'}>{r.risk_level}</Badge>
        </div>
      ),
    },
    {
      key: 'interventions',
      header: 'Recommended Interventions',
      render: (r) => (
        <div className="flex flex-wrap gap-1">
          {r.interventions.map((inv) => (
            <Badge key={inv} variant="neutral">
              {inv}
            </Badge>
          ))}
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">At-Risk Student Radar (ML)</h1>
          <p className="text-sm text-muted mt-1">
            Early warning list generated from ML placement predictions with targeted interventions.
          </p>
        </div>
        <Button
          variant="secondary"
          loading={retrainMut.isPending}
          onClick={() => retrainMut.mutate()}
          icon={<Cpu className="w-4 h-4" />}
        >
          Retrain ML Model
        </Button>
      </div>

      <Card warm className="flex flex-col md:flex-row items-end gap-4">
        <div className="w-full md:w-44">
          <Select
            label="Filter Batch"
            value={batchFilter}
            onChange={(e) => setBatchFilter(e.target.value)}
            options={[
              { value: '', label: 'All Batches' },
              ...['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` })),
            ]}
          />
        </div>
        <div className="flex-1 w-full">
          <Input
            label={`Bulk Nudge Message (${selectedIds.length > 0 ? `${selectedIds.length} selected` : 'Top 15 highest risk'})`}
            value={nudgeMessage}
            onChange={(e) => setNudgeMessage(e.target.value)}
          />
        </div>
        <Button
          variant="primary"
          loading={nudgeMut.isPending}
          onClick={() => nudgeMut.mutate()}
          icon={<BellRing className="w-4 h-4" />}
        >
          Send Bulk Nudge
        </Button>
      </Card>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <Table data={students} columns={columns} keyExtractor={(r) => r.user_id} pageSize={10} />
      )}
    </div>
  );
};
