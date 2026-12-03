import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, Megaphone, Plus, Users } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  Drawer,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface DriveItem {
  id: number;
  job_id: number;
  company_name: string;
  job_title: string;
  package_lpa: number;
  min_cgpa: number;
  max_backlogs: number;
  allowed_branches: string[];
  drive_date: string;
  mode: string;
  rounds: string[];
  status: string;
  eligible_students_count: number;
  applications_count: number;
}

interface CompanyOption {
  id: number;
  name: string;
  industry: string;
}

interface DriveApp {
  application_id: number;
  student_id: number;
  name: string;
  roll_no: string;
  branch: string;
  cgpa: number;
  match_score: number;
  status: string;
}

export const AdminDrivesPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [createOpen, setCreateOpen] = useState(false);
  const [inspectDrive, setInspectDrive] = useState<DriveItem | null>(null);
  const [selectedAppIds, setSelectedAppIds] = useState<number[]>([]);
  const [bulkStatus, setBulkStatus] = useState('shortlisted');

  const [form, setForm] = useState({
    company_id: '1',
    title: 'Software Engineer — Campus Drive',
    package_lpa: '12.5',
    min_cgpa: '7.0',
    max_backlogs: '0',
    allowed_branches: 'CSE, IT, ECE',
    required_skills: 'Python, SQL, Data Structures & Algorithms, React',
    drive_date: new Date(Date.now() + 7 * 86400_000).toISOString().slice(0, 10),
    mode: 'On-Campus',
  });

  const { data: drives = [], isLoading } = useQuery<DriveItem[]>({
    queryKey: ['admin-drives'],
    queryFn: () => apiFetch<DriveItem[]>('/admin/drives'),
  });

  const { data: companies = [] } = useQuery<CompanyOption[]>({
    queryKey: ['admin-companies'],
    queryFn: () => apiFetch<CompanyOption[]>('/admin/companies'),
  });

  const { data: driveApps = [], refetch: refetchApps } = useQuery<DriveApp[]>({
    queryKey: ['drive-apps', inspectDrive?.id],
    queryFn: () => apiFetch<DriveApp[]>(`/admin/drives/${inspectDrive!.id}/applications`),
    enabled: Boolean(inspectDrive),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch<{ eligible_notified_count: number }>('/admin/drives', {
        method: 'POST',
        body: JSON.stringify({
          company_id: Number(form.company_id),
          title: form.title,
          package_lpa: Number(form.package_lpa),
          min_cgpa: Number(form.min_cgpa),
          max_backlogs: Number(form.max_backlogs),
          allowed_branches: form.allowed_branches.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean),
          required_skills: form.required_skills.split(',').map((s) => s.trim()).filter(Boolean),
          drive_date: `${form.drive_date}T10:00:00Z`,
          mode: form.mode,
        }),
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['admin-drives'] });
      qc.invalidateQueries({ queryKey: ['admin-analytics'] });
      setCreateOpen(false);
      showToast(`Drive created! Auto-notified ${res.eligible_notified_count} eligible students.`, 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const bulkMut = useMutation({
    mutationFn: () =>
      apiFetch('/admin/drives/bulk-status', {
        method: 'PATCH',
        body: JSON.stringify({ application_ids: selectedAppIds, status: bulkStatus }),
      }),
    onSuccess: () => {
      setSelectedAppIds([]);
      refetchApps();
      showToast('Updated candidate statuses in bulk!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Placement Drives & Eligibility</h1>
          <p className="text-sm text-muted mt-1">
            Create drives with CGPA/branch rules — PlaceIQ automatically finds and notifies every eligible student.
          </p>
        </div>
        <Button variant="primary" onClick={() => setCreateOpen(true)} icon={<Plus className="w-4 h-4" />}>
          Create Placement Drive
        </Button>
      </div>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {drives.map((d) => (
            <Card key={d.id} className="flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-display font-bold uppercase text-muted">
                      {d.company_name} · {d.mode}
                    </div>
                    <h2 className="text-xl font-display font-extrabold mt-0.5">{d.job_title}</h2>
                  </div>
                  <Badge variant="highlight">{d.package_lpa} LPA</Badge>
                </div>
                <div className="flex flex-wrap gap-2 mt-3">
                  <Badge variant="neutral">Min CGPA {d.min_cgpa}</Badge>
                  <Badge variant="neutral">Max BL {d.max_backlogs}</Badge>
                  <Badge variant="neutral">{d.allowed_branches.join(', ')}</Badge>
                </div>
                <div className="mt-3 text-xs text-muted flex items-center gap-4">
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5" /> {new Date(d.drive_date).toLocaleDateString()}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Users className="w-3.5 h-3.5" /> {d.eligible_students_count} Eligible · {d.applications_count} Applied
                  </span>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t-2 border-ink/15">
                <Badge variant={d.status === 'scheduled' ? 'success' : 'neutral'}>{d.status.toUpperCase()}</Badge>
                <Button size="sm" variant="secondary" onClick={() => setInspectDrive(d)}>
                  Manage Rounds & Results
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create New Campus Drive" size="lg">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate();
          }}
          className="grid grid-cols-1 sm:grid-cols-2 gap-4"
        >
          <Select
            label="Company"
            value={form.company_id}
            onChange={(e) => setForm({ ...form, company_id: e.target.value })}
            options={companies.map((c) => ({ value: String(c.id), label: c.name }))}
          />
          <Input
            label="Job / Drive Title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            required
          />
          <Input
            label="Package (LPA)"
            type="number"
            step="0.5"
            value={form.package_lpa}
            onChange={(e) => setForm({ ...form, package_lpa: e.target.value })}
            required
          />
          <Input
            label="Minimum CGPA"
            type="number"
            step="0.1"
            value={form.min_cgpa}
            onChange={(e) => setForm({ ...form, min_cgpa: e.target.value })}
            required
          />
          <Input
            label="Max Backlogs"
            type="number"
            value={form.max_backlogs}
            onChange={(e) => setForm({ ...form, max_backlogs: e.target.value })}
            required
          />
          <Select
            label="Mode"
            value={form.mode}
            onChange={(e) => setForm({ ...form, mode: e.target.value })}
            options={[
              { value: 'On-Campus', label: 'On-Campus' },
              { value: 'Virtual', label: 'Virtual' },
              { value: 'Hybrid', label: 'Hybrid' },
            ]}
          />
          <Input
            label="Allowed Branches (comma separated)"
            value={form.allowed_branches}
            onChange={(e) => setForm({ ...form, allowed_branches: e.target.value })}
          />
          <Input
            label="Drive Date"
            type="date"
            value={form.drive_date}
            onChange={(e) => setForm({ ...form, drive_date: e.target.value })}
          />
          <div className="sm:col-span-2">
            <Textarea
              label="Required Skills (comma separated)"
              value={form.required_skills}
              onChange={(e) => setForm({ ...form, required_skills: e.target.value })}
            />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" loading={createMut.isPending} icon={<Megaphone className="w-4 h-4" />}>
              Publish Drive & Auto-Notify Eligible Students
            </Button>
          </div>
        </form>
      </Modal>

      <Drawer
        open={Boolean(inspectDrive)}
        onClose={() => setInspectDrive(null)}
        title={inspectDrive ? `${inspectDrive.company_name} Applicants` : 'Applicants'}
      >
        <div className="flex flex-col gap-4">
          <div className="flex items-end gap-2">
            <Select
              label="Bulk Action"
              value={bulkStatus}
              onChange={(e) => setBulkStatus(e.target.value)}
              options={[
                { value: 'shortlisted', label: 'Shortlist' },
                { value: 'interview', label: 'Move to Interview' },
                { value: 'selected', label: 'Mark Selected' },
                { value: 'rejected', label: 'Mark Rejected' },
              ]}
            />
            <Button
              size="sm"
              disabled={selectedAppIds.length === 0}
              loading={bulkMut.isPending}
              onClick={() => bulkMut.mutate()}
            >
              Apply ({selectedAppIds.length})
            </Button>
          </div>
          {driveApps.length === 0 ? (
            <p className="text-sm text-muted">No applicants yet for this drive.</p>
          ) : (
            driveApps.map((a) => (
              <label
                key={a.application_id}
                className="p-3 rounded-card bg-surface-warm nb-border flex items-center justify-between gap-2 cursor-pointer"
              >
                <div className="flex items-center gap-2.5">
                  <input
                    type="checkbox"
                    checked={selectedAppIds.includes(a.application_id)}
                    onChange={() =>
                      setSelectedAppIds((prev) =>
                        prev.includes(a.application_id)
                          ? prev.filter((x) => x !== a.application_id)
                          : [...prev, a.application_id]
                      )
                    }
                    className="w-4 h-4 accent-[#C8173F]"
                  />
                  <div>
                    <div className="font-display font-bold text-sm">{a.name}</div>
                    <div className="text-xs text-muted">
                      {a.roll_no} · {a.cgpa} CGPA · {a.match_score}% match
                    </div>
                  </div>
                </div>
                <Badge variant={a.status === 'selected' ? 'success' : 'neutral'}>{a.status}</Badge>
              </label>
            ))
          )}
        </div>
      </Drawer>
    </div>
  );
};
