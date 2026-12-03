import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, FileSpreadsheet, Upload } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  Drawer,
  FileUpload,
  Input,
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
  email: string;
  roll_no: string;
  branch: string;
  batch: number;
  cgpa: number;
  backlogs: number;
  target_role: string;
  placed: boolean;
  probability: number;
  risk_level: string;
}

interface CsvImportResponse {
  imported_count: number;
  error_count: number;
  errors: Array<{ row: number; email: string; reason: string }>;
}

export const AdminStudentsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [search, setSearch] = useState('');
  const [branch, setBranch] = useState('');
  const [minCgpa, setMinCgpa] = useState('0');
  const [risk, setRisk] = useState('');
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvReport, setCsvReport] = useState<CsvImportResponse | null>(null);
  const [viewId, setViewId] = useState<number | null>(null);

  const { data, isLoading } = useQuery<{ items: AdminStudentRow[]; total: number }>({
    queryKey: ['admin-students', search, branch, minCgpa, risk],
    queryFn: () =>
      apiFetch(
        `/admin/students?q=${encodeURIComponent(search)}&branch=${branch}&min_cgpa=${minCgpa || 0}&risk=${risk}&page_size=200`
      ),
  });

  const { data: detail } = useQuery<StudentProfile>({
    queryKey: ['admin-student-detail', viewId],
    queryFn: () => apiFetch<StudentProfile>(`/admin/students/${viewId}`),
    enabled: Boolean(viewId),
  });

  const importMut = useMutation({
    mutationFn: async () => {
      if (!csvFile) throw new Error('Choose a CSV file first');
      const fd = new FormData();
      fd.append('file', csvFile);
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/admin/students/import-csv`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ message: 'CSV import failed' }));
        throw new Error(err.message || 'CSV import failed');
      }
      return res.json() as Promise<CsvImportResponse>;
    },
    onSuccess: (res) => {
      setCsvReport(res);
      qc.invalidateQueries({ queryKey: ['admin-students'] });
      qc.invalidateQueries({ queryKey: ['admin-analytics'] });
      showToast(`Imported ${res.imported_count} students (${res.error_count} errors).`, res.error_count > 0 ? 'warning' : 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const columns: Column<AdminStudentRow>[] = [
    {
      key: 'name',
      header: 'Student',
      sortable: true,
      sortValue: (r) => r.name,
      render: (r) => (
        <div>
          <div className="font-display font-bold">{r.name}</div>
          <div className="text-xs text-muted">
            {r.roll_no} · {r.email}
          </div>
        </div>
      ),
    },
    {
      key: 'branch',
      header: 'Branch',
      sortable: true,
      sortValue: (r) => r.branch,
      render: (r) => <Badge variant="neutral">{r.branch}</Badge>,
    },
    {
      key: 'cgpa',
      header: 'CGPA',
      sortable: true,
      sortValue: (r) => r.cgpa,
      render: (r) => <span className="font-bold">{r.cgpa.toFixed(2)}</span>,
    },
    {
      key: 'backlogs',
      header: 'Backlogs',
      sortable: true,
      sortValue: (r) => r.backlogs,
      render: (r) => <span>{r.backlogs}</span>,
    },
    {
      key: 'risk',
      header: 'ML Prediction',
      sortable: true,
      sortValue: (r) => r.probability,
      render: (r) => (
        <div className="flex items-center gap-2">
          <span className="font-bold">{r.probability}%</span>
          <Badge
            variant={
              r.risk_level === 'Low' ? 'success' : r.risk_level === 'Medium' ? 'warning' : 'danger'
            }
          >
            {r.risk_level}
          </Badge>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) =>
        r.placed ? <Badge variant="success">Placed</Badge> : <Badge variant="neutral">Seeking</Badge>,
    },
    {
      key: 'actions',
      header: 'Profile',
      render: (r) => (
        <Button size="sm" variant="secondary" onClick={() => setViewId(r.user_id)} icon={<Eye className="w-3.5 h-3.5" />}>
          View
        </Button>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Student Directory & CSV Bulk Import</h1>
          <p className="text-sm text-muted mt-1">
            Search, filter, inspect portfolios, and bulk onboard cohorts via validated CSV upload.
          </p>
        </div>
        <Badge variant="highlight">{data?.total || 0} Students</Badge>
      </div>

      {/* CSV Bulk Import */}
      <Card warm className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-accent" /> Bulk CSV Import
          </h2>
          <span className="text-xs font-mono bg-surface px-2.5 py-1 rounded-lg nb-border">
            Required headers: name,email,roll_no,branch,batch,cgpa
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
          <div className="md:col-span-8">
            <FileUpload
              accept=".csv"
              label="Upload Student Roster (.csv)"
              helperText="Validates email format, CGPA (0–10), and duplicate roll numbers row-by-row."
              onFileSelect={(f) => setCsvFile(f)}
            />
          </div>
          <div className="md:col-span-4 flex flex-col gap-2">
            <Button
              variant="primary"
              disabled={!csvFile}
              loading={importMut.isPending}
              onClick={() => importMut.mutate()}
              icon={<Upload className="w-4 h-4" />}
            >
              Run CSV Import
            </Button>
          </div>
        </div>

        {csvReport && (
          <div className="p-4 rounded-card bg-surface nb-border flex flex-col gap-2">
            <div className="flex flex-wrap gap-2">
              <Badge variant="success">Imported: {csvReport.imported_count}</Badge>
              <Badge variant={csvReport.error_count > 0 ? 'danger' : 'neutral'}>
                Errors: {csvReport.error_count}
              </Badge>
            </div>
            {csvReport.errors.length > 0 && (
              <ul className="text-xs text-danger font-semibold list-disc pl-5 mt-1">
                {csvReport.errors.map((e, i) => (
                  <li key={i}>
                    Row {e.row} ({e.email || 'no email'}): {e.reason}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search name, roll, email..." />
        <Select
          value={branch}
          onChange={(e) => setBranch(e.target.value)}
          options={[
            { value: '', label: 'All Branches' },
            ...['CSE', 'IT', 'ECE', 'EEE', 'ME', 'CE'].map((b) => ({ value: b, label: b })),
          ]}
        />
        <Input
          type="number"
          step="0.5"
          min="0"
          max="10"
          value={minCgpa}
          onChange={(e) => setMinCgpa(e.target.value)}
          placeholder="Min CGPA"
          aria-label="Minimum CGPA"
        />
        <Select
          value={risk}
          onChange={(e) => setRisk(e.target.value)}
          options={[
            { value: '', label: 'All Risk Tiers' },
            { value: 'Low', label: 'Low Risk' },
            { value: 'Medium', label: 'Medium Risk' },
            { value: 'High', label: 'High Risk' },
          ]}
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <Table
          data={data?.items || []}
          columns={columns}
          keyExtractor={(r) => r.user_id}
          pageSize={12}
        />
      )}

      <Drawer open={Boolean(viewId)} onClose={() => setViewId(null)} title="Student Portfolio">
        {!detail ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <div className="flex flex-col gap-4 text-sm">
            <div>
              <h3 className="text-xl font-display font-extrabold">{detail.name}</h3>
              <p className="text-xs text-muted">
                {detail.roll_no} · {detail.branch} · Batch {detail.batch}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-2 p-3 rounded-card bg-surface-warm nb-border text-xs">
              <div>
                <strong>CGPA:</strong> {detail.cgpa}
              </div>
              <div>
                <strong>Backlogs:</strong> {detail.backlogs}
              </div>
              <div>
                <strong>10th / 12th:</strong> {detail.tenth_pct}% / {detail.twelfth_pct}%
              </div>
              <div>
                <strong>Target:</strong> {detail.target_role}
              </div>
            </div>
            <div>
              <strong className="text-xs uppercase font-display">Skills</strong>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                {detail.skills.map((s) => (
                  <Badge key={s.skill_id} variant="neutral">
                    {s.skill_name} (L{s.level})
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <strong className="text-xs uppercase font-display">Projects ({detail.projects.length})</strong>
              <ul className="mt-1 flex flex-col gap-2">
                {detail.projects.map((p) => (
                  <li key={p.id} className="p-2.5 rounded-lg bg-surface-warm nb-border text-xs">
                    <div className="font-bold">{p.title}</div>
                    <div className="text-muted">{p.description}</div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
};
