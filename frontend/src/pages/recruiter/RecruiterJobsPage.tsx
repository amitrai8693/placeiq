import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Edit3, Plus } from 'lucide-react';
import { Badge, Button, Card, Input, Modal, Select, Skeleton, Textarea } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface RecruiterJob {
  id: number;
  title: string;
  description: string;
  required_skills: string[];
  package_lpa: number;
  location: string;
  job_type: string;
  min_cgpa: number;
  max_backlogs: number;
  allowed_branches: string[];
  deadline: string;
  status: string;
  applications_count: number;
  shortlisted_count: number;
}

export const RecruiterJobsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [modalOpen, setModalOpen] = useState(false);
  const [editId, setEditId] = useState<number | null>(null);

  const [form, setForm] = useState({
    title: '',
    description: '',
    required_skills: 'Python, FastAPI, React, SQL',
    package_lpa: '12.0',
    location: 'Bengaluru',
    job_type: 'Full-Time',
    min_cgpa: '7.0',
    max_backlogs: '0',
    allowed_branches: 'CSE, IT, ECE',
    status: 'open',
  });

  const { data: jobs = [], isLoading } = useQuery<RecruiterJob[]>({
    queryKey: ['recruiter-jobs'],
    queryFn: () => apiFetch<RecruiterJob[]>('/recruiter/jobs'),
  });

  const saveMut = useMutation({
    mutationFn: () => {
      const payload = {
        title: form.title,
        description: form.description,
        required_skills: form.required_skills.split(',').map((s) => s.trim()).filter(Boolean),
        package_lpa: Number(form.package_lpa),
        location: form.location,
        job_type: form.job_type,
        min_cgpa: Number(form.min_cgpa),
        max_backlogs: Number(form.max_backlogs),
        allowed_branches: form.allowed_branches.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean),
        status: form.status,
      };
      return editId
        ? apiFetch(`/recruiter/jobs/${editId}`, { method: 'PUT', body: JSON.stringify(payload) })
        : apiFetch('/recruiter/jobs', { method: 'POST', body: JSON.stringify(payload) });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['recruiter-jobs'] });
      qc.invalidateQueries({ queryKey: ['recruiter-company'] });
      setModalOpen(false);
      setEditId(null);
      showToast(editId ? 'Job updated!' : 'New job posted!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const openNew = () => {
    setEditId(null);
    setForm({
      title: '',
      description: '',
      required_skills: 'Python, FastAPI, React, SQL',
      package_lpa: '12.0',
      location: 'Bengaluru',
      job_type: 'Full-Time',
      min_cgpa: '7.0',
      max_backlogs: '0',
      allowed_branches: 'CSE, IT, ECE',
      status: 'open',
    });
    setModalOpen(true);
  };

  const openEdit = (j: RecruiterJob) => {
    setEditId(j.id);
    setForm({
      title: j.title,
      description: j.description,
      required_skills: j.required_skills.join(', '),
      package_lpa: String(j.package_lpa),
      location: j.location,
      job_type: j.job_type,
      min_cgpa: String(j.min_cgpa),
      max_backlogs: String(j.max_backlogs),
      allowed_branches: j.allowed_branches.join(', '),
      status: j.status,
    });
    setModalOpen(true);
  };

  if (isLoading) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Post & Manage Jobs</h1>
          <p className="text-sm text-muted mt-1">
            Define required skills and eligibility rules for instant campus AI matching.
          </p>
        </div>
        <Button variant="primary" onClick={openNew} icon={<Plus className="w-4 h-4" />}>
          Post Job Role
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {jobs.map((j) => (
          <Card key={j.id} className="flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-xl font-display font-extrabold">{j.title}</h2>
                <Badge variant="highlight">{j.package_lpa} LPA</Badge>
              </div>
              <p className="text-xs text-muted mt-1">
                {j.location} · {j.job_type} · Min CGPA {j.min_cgpa} · Max BL {j.max_backlogs}
              </p>
              <p className="text-sm mt-2">{j.description}</p>
              <div className="flex flex-wrap gap-1.5 mt-3">
                {j.required_skills.map((s) => (
                  <Badge key={s} variant="neutral">
                    {s}
                  </Badge>
                ))}
              </div>
            </div>
            <div className="flex items-center justify-between pt-2 border-t-2 border-ink/15">
              <div className="flex items-center gap-2">
                <Badge variant={j.status === 'open' ? 'success' : 'neutral'}>{j.status.toUpperCase()}</Badge>
                <span className="text-xs font-bold">{j.applications_count} Applicants</span>
              </div>
              <Button size="sm" variant="secondary" onClick={() => openEdit(j)} icon={<Edit3 className="w-3.5 h-3.5" />}>
                Edit
              </Button>
            </div>
          </Card>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editId ? 'Edit Job' : 'Post New Job'} size="lg">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
          className="grid grid-cols-1 sm:grid-cols-2 gap-4"
        >
          <Input label="Role Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          <Input label="Package (LPA)" type="number" step="0.5" value={form.package_lpa} onChange={(e) => setForm({ ...form, package_lpa: e.target.value })} required />
          <Input label="Location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
          <Select
            label="Job Type"
            value={form.job_type}
            onChange={(e) => setForm({ ...form, job_type: e.target.value })}
            options={[
              { value: 'Full-Time', label: 'Full-Time' },
              { value: 'Internship + PPO', label: 'Internship + PPO' },
            ]}
          />
          <Input label="Min CGPA" type="number" step="0.1" value={form.min_cgpa} onChange={(e) => setForm({ ...form, min_cgpa: e.target.value })} />
          <Input label="Max Backlogs" type="number" value={form.max_backlogs} onChange={(e) => setForm({ ...form, max_backlogs: e.target.value })} />
          <Input label="Allowed Branches (comma separated)" value={form.allowed_branches} onChange={(e) => setForm({ ...form, allowed_branches: e.target.value })} />
          <Select
            label="Status"
            value={form.status}
            onChange={(e) => setForm({ ...form, status: e.target.value })}
            options={[
              { value: 'open', label: 'Open' },
              { value: 'closed', label: 'Closed' },
            ]}
          />
          <div className="sm:col-span-2">
            <Input label="Required Skills (comma separated)" value={form.required_skills} onChange={(e) => setForm({ ...form, required_skills: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <Textarea label="Job Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} required />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" loading={saveMut.isPending}>
              {editId ? 'Update Job' : 'Publish Job'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
