import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Edit3, Eye, Plus } from 'lucide-react';
import {
  Badge,
  Button,
  Drawer,
  Input,
  Modal,
  SearchBar,
  Select,
  Skeleton,
  Table,
  Column,
} from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';
import { StudentProfile } from '../../types/student';

interface AdminStudentRow {
  user_id: number;
  name: string;
  display_name: string;
  email: string | null;
  roll_no: string;
  program: string;
  year: string;
  batch_division: string;
  branch: string;
  passout_year: number;
  profile_claimed: boolean;
  is_active: boolean;
  completeness_pct: number;
  cgpa: number;
  backlogs: number;
  target_role: string;
  placed: boolean;
  probability: number;
  risk_level: string;
}

export const AdminStudentsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [search, setSearch] = useState('');
  const [batchDiv, setBatchDiv] = useState('');
  const [claimedFilter, setClaimedFilter] = useState('');
  const [minComp, setMinComp] = useState('0');
  const [viewId, setViewId] = useState<number | null>(null);

  const [addOpen, setAddOpen] = useState(false);
  const [newForm, setNewForm] = useState({ roll_no: '', display_name: '', batch_division: 'A', email: '', phone: '' });

  const [editTarget, setEditTarget] = useState<AdminStudentRow | null>(null);
  const [editForm, setEditForm] = useState({ display_name: '', batch_division: 'A', is_active: true });

  const { data, isLoading } = useQuery<{ items: AdminStudentRow[]; total: number }>({
    queryKey: ['admin-students', search, batchDiv, claimedFilter, minComp],
    queryFn: () =>
      apiFetch(
        `/tpo/students?q=${encodeURIComponent(search)}&batch=${batchDiv}&claimed=${claimedFilter}&min_completeness=${minComp || 0}&page_size=350`
      ),
  });

  const { data: detail } = useQuery<StudentProfile>({
    queryKey: ['admin-student-detail', viewId],
    queryFn: () => apiFetch<StudentProfile>(`/tpo/students/${viewId}`),
    enabled: Boolean(viewId),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch('/tpo/students', {
        method: 'POST',
        body: JSON.stringify({
          roll_no: newForm.roll_no,
          display_name: newForm.display_name,
          batch_division: newForm.batch_division,
          email: newForm.email.trim() || null,
          phone: newForm.phone,
        }),
      }),
    onSuccess: () => {
      setAddOpen(false);
      setNewForm({ roll_no: '', display_name: '', batch_division: 'A', email: '', phone: '' });
      qc.invalidateQueries({ queryKey: ['admin-students'] });
      qc.invalidateQueries({ queryKey: ['admin-batches'] });
      showToast('Student added to roster!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const editMut = useMutation({
    mutationFn: () =>
      apiFetch(`/tpo/students/${editTarget!.user_id}`, {
        method: 'PATCH',
        body: JSON.stringify(editForm),
      }),
    onSuccess: () => {
      setEditTarget(null);
      qc.invalidateQueries({ queryKey: ['admin-students'] });
      qc.invalidateQueries({ queryKey: ['admin-batches'] });
      showToast('Student record updated (audit logged).', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const exportCsv = async () => {
    try {
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/tpo/students/export-csv?batch=${batchDiv}`, {
        credentials: 'include',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error('Export failed');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'placeiq_students_export.csv';
      a.click();
      URL.revokeObjectURL(url);
      showToast('Exported student CSV!', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Export failed', 'error');
    }
  };

  const columns: Column<AdminStudentRow>[] = [
    {
      key: 'roll',
      header: 'Roll',
      sortable: true,
      sortValue: (r) => Number(r.roll_no) || r.roll_no,
      render: (r) => <span className="font-display font-extrabold">{r.roll_no}</span>,
    },
    {
      key: 'name',
      header: 'Display Name',
      sortable: true,
      sortValue: (r) => r.display_name,
      render: (r) => (
        <div>
          <div className="font-display font-bold">{r.display_name}</div>
          <div className="text-xs text-muted">{r.email || 'No email yet'}</div>
        </div>
      ),
    },
    {
      key: 'batch',
      header: 'Batch',
      sortable: true,
      sortValue: (r) => r.batch_division,
      render: (r) => (
        <Badge variant="highlight">
          {r.program} {r.year} · {r.batch_division}
        </Badge>
      ),
    },
    {
      key: 'claimed',
      header: 'Claimed',
      render: (r) => (
        <Badge variant={r.profile_claimed ? 'success' : 'warning'}>
          {r.profile_claimed ? 'Activated' : 'Unclaimed'}
        </Badge>
      ),
    },
    {
      key: 'comp',
      header: 'Profile %',
      sortable: true,
      sortValue: (r) => r.completeness_pct,
      render: (r) => <span className="font-bold">{r.completeness_pct}%</span>,
    },
    {
      key: 'active',
      header: 'Account',
      render: (r) => (
        <Badge variant={r.is_active ? 'neutral' : 'danger'}>{r.is_active ? 'Active' : 'Inactive'}</Badge>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div className="flex gap-1.5">
          <Button size="sm" variant="secondary" onClick={() => setViewId(r.user_id)} icon={<Eye className="w-3.5 h-3.5" />}>
            View
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setEditTarget(r);
              setEditForm({
                display_name: r.display_name,
                batch_division: r.batch_division,
                is_active: r.is_active,
              });
            }}
            icon={<Edit3 className="w-3.5 h-3.5" />}
          >
            Edit
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Student Directory &amp; Management</h1>
          <p className="text-sm text-muted mt-1">
            Search by roll number or display name, filter by Batch A–E or activation status, edit or export CSV.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={exportCsv} icon={<Download className="w-4 h-4" />}>
            Export CSV
          </Button>
          <Button variant="primary" size="sm" onClick={() => setAddOpen(true)} icon={<Plus className="w-4 h-4" />}>
            Add Student
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search roll no or name..." />
        <Select
          value={batchDiv}
          onChange={(e) => setBatchDiv(e.target.value)}
          options={[
            { value: '', label: 'All Batches (A–E)' },
            ...['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` })),
          ]}
        />
        <Select
          value={claimedFilter}
          onChange={(e) => setClaimedFilter(e.target.value)}
          options={[
            { value: '', label: 'All Activation States' },
            { value: 'claimed', label: 'Activated / Claimed' },
            { value: 'unclaimed', label: 'Unclaimed Only' },
          ]}
        />
        <Select
          value={minComp}
          onChange={(e) => setMinComp(e.target.value)}
          options={[
            { value: '0', label: 'Any Profile Completeness' },
            { value: '50', label: 'Completeness >= 50%' },
            { value: '80', label: 'Completeness >= 80%' },
          ]}
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <Table data={data?.items || []} columns={columns} keyExtractor={(r) => r.user_id} pageSize={15} />
      )}

      <Drawer open={Boolean(viewId)} onClose={() => setViewId(null)} title="Student Portfolio">
        {!detail ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <div className="flex flex-col gap-4 text-sm">
            <div>
              <Badge variant="highlight">
                {detail.program} {detail.year} - Batch {detail.batch_division} - Roll {detail.roll_no}
              </Badge>
              <h3 className="text-xl font-display font-extrabold mt-2">{detail.display_name}</h3>
            </div>
            <div className="grid grid-cols-2 gap-2 p-3 rounded-card bg-surface-warm nb-border text-xs">
              <div><strong>CGPA:</strong> {detail.cgpa}</div>
              <div><strong>Backlogs:</strong> {detail.backlogs}</div>
              <div><strong>10th / 12th:</strong> {detail.tenth_pct}% / {detail.twelfth_pct}%</div>
              <div><strong>Completeness:</strong> {detail.completeness.percentage}%</div>
            </div>
            <div>
              <strong className="text-xs uppercase font-display">Skills ({detail.skills.length})</strong>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                {detail.skills.map((s) => (
                  <Badge key={s.skill_id} variant="neutral">{s.skill_name} (L{s.level})</Badge>
                ))}
              </div>
            </div>
          </div>
        )}
      </Drawer>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add Student to Roster">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input label="Roll Number" value={newForm.roll_no} onChange={(e) => setNewForm({ ...newForm, roll_no: e.target.value })} required />
          <Input label="Display Name (First + Surname)" value={newForm.display_name} onChange={(e) => setNewForm({ ...newForm, display_name: e.target.value })} required />
          <Select
            label="Batch Division"
            value={newForm.batch_division}
            onChange={(e) => setNewForm({ ...newForm, batch_division: e.target.value })}
            options={['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` }))}
          />
          <Input label="Email (Optional)" type="email" value={newForm.email} onChange={(e) => setNewForm({ ...newForm, email: e.target.value })} />
          <Input label="Phone (Optional)" value={newForm.phone} onChange={(e) => setNewForm({ ...newForm, phone: e.target.value })} />
          <Button type="submit" loading={createMut.isPending}>Add Student</Button>
        </form>
      </Modal>

      <Modal open={Boolean(editTarget)} onClose={() => setEditTarget(null)} title={`Edit Roll ${editTarget?.roll_no || ''}`}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            editMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input
            label="Display Name"
            value={editForm.display_name}
            onChange={(e) => setEditForm({ ...editForm, display_name: e.target.value })}
            required
          />
          <Select
            label="Move to Batch Division"
            value={editForm.batch_division}
            onChange={(e) => setEditForm({ ...editForm, batch_division: e.target.value })}
            options={['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` }))}
          />
          <Select
            label="Account Status"
            value={String(editForm.is_active)}
            onChange={(e) => setEditForm({ ...editForm, is_active: e.target.value === 'true' })}
            options={[
              { value: 'true', label: 'Active' },
              { value: 'false', label: 'Deactivated' },
            ]}
          />
          <Button type="submit" loading={editMut.isPending}>Save Changes (Audit Logged)</Button>
        </form>
      </Modal>
    </div>
  );
};
