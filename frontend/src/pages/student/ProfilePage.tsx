import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Award,
  Briefcase,
  CheckCircle2,
  FolderGit2,
  Plus,
  Save,
  Trash2,
  UserCheck,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  Chip,
  EmptyState,
  Input,
  Modal,
  ProgressRing,
  Select,
  Skeleton,
  Textarea,
} from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';
import { SkillItem, StudentProfile } from '../../types/student';

export const ProfilePage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const { data: profile, isLoading } = useQuery<StudentProfile>({
    queryKey: ['student-profile'],
    queryFn: () => apiFetch<StudentProfile>('/students/me'),
  });

  const { data: allSkills = [] } = useQuery<SkillItem[]>({
    queryKey: ['skills-catalog'],
    queryFn: () => apiFetch<SkillItem[]>('/skills'),
  });

  const [form, setForm] = useState({
    display_name: '',
    branch: 'MCA',
    passout_year: '2028',
    cgpa: '0',
    backlogs: '0',
    tenth_pct: '0',
    twelfth_pct: '0',
    phone: '',
    github_url: '',
    linkedin_url: '',
    target_role: 'Software Development Engineer',
    about: '',
  });

  const [selectedSkillId, setSelectedSkillId] = useState<string>('');
  const [skillLevel, setSkillLevel] = useState<string>('4');

  const [projModal, setProjModal] = useState(false);
  const [projForm, setProjForm] = useState({ title: '', description: '', tech_stack: '', link: '' });

  const [internModal, setInternModal] = useState(false);
  const [internForm, setInternForm] = useState({
    company: '',
    role: '',
    duration_months: '2',
    description: '',
  });

  const [certModal, setCertModal] = useState(false);
  const [certForm, setCertForm] = useState({ title: '', issuer: '', year: '2025', link: '' });

  useEffect(() => {
    if (profile) {
      setForm({
        display_name: profile.display_name || profile.name,
        branch: profile.branch,
        passout_year: String(profile.passout_year),
        cgpa: String(profile.cgpa),
        backlogs: String(profile.backlogs),
        tenth_pct: String(profile.tenth_pct),
        twelfth_pct: String(profile.twelfth_pct),
        phone: profile.phone,
        github_url: profile.github_url,
        linkedin_url: profile.linkedin_url,
        target_role: profile.target_role,
        about: profile.about,
      });
    }
  }, [profile]);

  useEffect(() => {
    if (allSkills.length > 0 && !selectedSkillId) {
      setSelectedSkillId(String(allSkills[0].id));
    }
  }, [allSkills, selectedSkillId]);

  const updateProfileMut = useMutation({
    mutationFn: () =>
      apiFetch<StudentProfile>('/students/me', {
        method: 'PUT',
        body: JSON.stringify({
          display_name: form.display_name,
          branch: form.branch,
          passout_year: Number(form.passout_year),
          cgpa: Number(form.cgpa),
          backlogs: Number(form.backlogs),
          tenth_pct: Number(form.tenth_pct),
          twelfth_pct: Number(form.twelfth_pct),
          phone: form.phone,
          github_url: form.github_url,
          linkedin_url: form.linkedin_url,
          target_role: form.target_role,
          about: form.about,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      showToast('Profile saved successfully!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const addSkillMut = useMutation({
    mutationFn: () =>
      apiFetch('/skills/me', {
        method: 'POST',
        body: JSON.stringify({ skill_id: Number(selectedSkillId), level: Number(skillLevel) }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      showToast('Skill updated!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const removeSkillMut = useMutation({
    mutationFn: (skillId: number) => apiFetch(`/skills/me/${skillId}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      showToast('Skill removed.', 'info');
    },
  });

  const addProjectMut = useMutation({
    mutationFn: () =>
      apiFetch('/projects', {
        method: 'POST',
        body: JSON.stringify(projForm),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      setProjForm({ title: '', description: '', tech_stack: '', link: '' });
      setProjModal(false);
      showToast('Project added!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const delProjectMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/projects/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      showToast('Project deleted.', 'info');
    },
  });

  const addInternMut = useMutation({
    mutationFn: () =>
      apiFetch('/projects/internships', {
        method: 'POST',
        body: JSON.stringify({
          ...internForm,
          duration_months: Number(internForm.duration_months),
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      setInternForm({ company: '', role: '', duration_months: '2', description: '' });
      setInternModal(false);
      showToast('Internship added!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const delInternMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/projects/internships/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['student-profile'] }),
  });

  const addCertMut = useMutation({
    mutationFn: () =>
      apiFetch('/projects/certifications', {
        method: 'POST',
        body: JSON.stringify({ ...certForm, year: Number(certForm.year) }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-profile'] });
      setCertForm({ title: '', issuer: '', year: '2025', link: '' });
      setCertModal(false);
      showToast('Certification added!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const delCertMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/projects/certifications/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['student-profile'] }),
  });

  if (isLoading || !profile) {
    return (
      <div className="flex flex-col gap-5">
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-2 mb-1">
            <Badge variant="neutral">
              {profile.program} {profile.year} - Batch {profile.batch_division} - Roll {profile.roll_no}
            </Badge>
            <Badge variant="neutral">Sem {profile.semester}</Badge>
          </div>
          <h1 className="text-3xl font-display font-extrabold">Profile &amp; Career Portfolio</h1>
          <p className="text-sm text-muted mt-1">
            Edit your display name (if multi-word) and complete academic metrics to unlock ML placement predictions.
          </p>
        </div>
        <Badge variant="highlight">Completeness: {profile.completeness.percentage}%</Badge>
      </div>

      {/* Completeness Meter */}
      <Card warm className="flex flex-col md:flex-row items-center gap-6">
        <ProgressRing
          value={profile.completeness.percentage}
          size={120}
          label="Complete"
          color={profile.completeness.percentage >= 80 ? 'var(--color-success)' : 'var(--color-accent)'}
        />
        <div className="flex-1">
          <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-accent" />
            Profile Readiness Checklist
          </h2>
          {profile.completeness.missing.length === 0 ? (
            <p className="text-sm text-success font-bold mt-2 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" /> All profile milestones completed! You are ready for AI predictions and drives.
            </p>
          ) : (
            <div className="mt-2 flex flex-wrap gap-2">
              {profile.completeness.missing.map((m) => (
                <Badge key={m} variant="warning">
                  Missing: {m}
                </Badge>
              ))}
            </div>
          )}
        </div>
      </Card>

      {/* Academic & Personal Info */}
      <Card>
        <h2 className="text-xl font-display font-extrabold mb-4">Academic & Contact Details</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updateProfileMut.mutate();
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
        >
          <Input
            label="Display Name (Editable)"
            value={form.display_name}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })}
            helperText="First + Surname only (update if you have a multi-word first name)"
            required
          />
          <Select
            label="Branch / Program"
            value={form.branch}
            onChange={(e) => setForm({ ...form, branch: e.target.value })}
            options={['MCA', 'CSE', 'IT', 'ECE', 'EEE', 'ME', 'CE'].map((b) => ({ value: b, label: b }))}
          />
          <Input
            label="Passout Year"
            type="number"
            value={form.passout_year}
            onChange={(e) => setForm({ ...form, passout_year: e.target.value })}
          />
          <Input
            label="CGPA (out of 10)"
            type="number"
            step="0.01"
            min="0"
            max="10"
            value={form.cgpa}
            onChange={(e) => setForm({ ...form, cgpa: e.target.value })}
          />
          <Input
            label="Active Backlogs"
            type="number"
            min="0"
            max="20"
            value={form.backlogs}
            onChange={(e) => setForm({ ...form, backlogs: e.target.value })}
          />
          <Input
            label="10th Percentage (%)"
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={form.tenth_pct}
            onChange={(e) => setForm({ ...form, tenth_pct: e.target.value })}
          />
          <Input
            label="12th Percentage (%)"
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={form.twelfth_pct}
            onChange={(e) => setForm({ ...form, twelfth_pct: e.target.value })}
          />
          <Input
            label="Phone Number"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
            placeholder="+91 98XXXXXXXX"
          />
          <Input
            label="Target Role"
            value={form.target_role}
            onChange={(e) => setForm({ ...form, target_role: e.target.value })}
          />
          <Input
            label="GitHub URL"
            value={form.github_url}
            onChange={(e) => setForm({ ...form, github_url: e.target.value })}
          />
          <Input
            label="LinkedIn URL"
            value={form.linkedin_url}
            onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })}
          />
          <div className="sm:col-span-2 lg:col-span-3">
            <Textarea
              label="Career Summary / About"
              value={form.about}
              onChange={(e) => setForm({ ...form, about: e.target.value })}
              placeholder="Write a concise 2-3 sentence summary of your engineering focus..."
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
            <Button type="submit" loading={updateProfileMut.isPending} icon={<Save className="w-4 h-4" />}>
              Save Profile Changes
            </Button>
          </div>
        </form>
      </Card>

      {/* Skills Matrix */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-xl font-display font-extrabold">Skills & Proficiency (1–5)</h2>
          <Badge variant="neutral">{profile.skills.length} skills</Badge>
        </div>

        <div className="flex flex-wrap items-end gap-3 mb-5 p-4 rounded-card bg-surface-warm nb-border">
          <div className="flex-1 min-w-[200px]">
            <Select
              label="Select Skill"
              value={selectedSkillId}
              onChange={(e) => setSelectedSkillId(e.target.value)}
              options={allSkills.map((s) => ({
                value: String(s.id),
                label: `${s.name} (${s.category})`,
              }))}
            />
          </div>
          <div className="w-36">
            <Select
              label="Level"
              value={skillLevel}
              onChange={(e) => setSkillLevel(e.target.value)}
              options={[
                { value: '1', label: '1 - Beginner' },
                { value: '2', label: '2 - Basic' },
                { value: '3', label: '3 - Intermediate' },
                { value: '4', label: '4 - Advanced' },
                { value: '5', label: '5 - Expert' },
              ]}
            />
          </div>
          <Button
            variant="highlight"
            onClick={() => addSkillMut.mutate()}
            loading={addSkillMut.isPending}
            icon={<Plus className="w-4 h-4" />}
          >
            Add / Update Skill
          </Button>
        </div>

        {profile.skills.length === 0 ? (
          <EmptyState title="No skills added yet" description="Add your core programming languages, frameworks, and tools above." />
        ) : (
          <div className="flex flex-wrap gap-2.5">
            {profile.skills.map((s) => (
              <Chip
                key={s.skill_id}
                active={s.level >= 4}
                onRemove={() => removeSkillMut.mutate(s.skill_id)}
              >
                {s.skill_name} · L{s.level}/5
              </Chip>
            ))}
          </div>
        )}
      </Card>

      {/* Projects */}
      <Card>
        <div className="flex items-center justify-between gap-3 mb-4">
          <h2 className="text-xl font-display font-extrabold flex items-center gap-2">
            <FolderGit2 className="w-5 h-5 text-accent" /> Projects
          </h2>
          <Button size="sm" onClick={() => setProjModal(true)} icon={<Plus className="w-4 h-4" />}>
            Add Project
          </Button>
        </div>
        {profile.projects.length === 0 ? (
          <EmptyState title="No projects yet" description="Showcase 2–3 impactful projects with measurable metrics." />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.projects.map((p) => (
              <div key={p.id} className="p-4 rounded-card bg-surface-warm nb-border nb-shadow-sm flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-display font-extrabold text-base">{p.title}</h3>
                    <button
                      type="button"
                      onClick={() => delProjectMut.mutate(p.id)}
                      aria-label={`Delete ${p.title}`}
                      className="p-1.5 rounded-lg hover:bg-surface text-danger"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                  <p className="text-xs font-bold text-accent mt-1">{p.tech_stack}</p>
                  <p className="text-sm text-muted mt-2">{p.description}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Internships & Certifications */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <div className="flex items-center justify-between gap-3 mb-4">
            <h2 className="text-xl font-display font-extrabold flex items-center gap-2">
              <Briefcase className="w-5 h-5 text-accent" /> Internships
            </h2>
            <Button size="sm" onClick={() => setInternModal(true)} icon={<Plus className="w-4 h-4" />}>
              Add
            </Button>
          </div>
          {profile.internships.length === 0 ? (
            <EmptyState title="No internships listed" description="Add summer or industry internships." />
          ) : (
            <div className="flex flex-col gap-3">
              {profile.internships.map((i) => (
                <div key={i.id} className="p-3.5 rounded-card bg-surface-warm nb-border flex justify-between gap-3">
                  <div>
                    <div className="font-display font-bold text-sm">
                      {i.role} · {i.company}
                    </div>
                    <div className="text-xs text-muted">{i.duration_months} months</div>
                    <p className="text-xs mt-1">{i.description}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => delInternMut.mutate(i.id)}
                    aria-label="Delete internship"
                    className="text-danger p-1 self-start"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-3 mb-4">
            <h2 className="text-xl font-display font-extrabold flex items-center gap-2">
              <Award className="w-5 h-5 text-accent" /> Certifications
            </h2>
            <Button size="sm" onClick={() => setCertModal(true)} icon={<Plus className="w-4 h-4" />}>
              Add
            </Button>
          </div>
          {profile.certifications.length === 0 ? (
            <EmptyState title="No certifications listed" description="Add verified cloud, ML, or programming credentials." />
          ) : (
            <div className="flex flex-col gap-3">
              {profile.certifications.map((c) => (
                <div key={c.id} className="p-3.5 rounded-card bg-surface-warm nb-border flex justify-between gap-3">
                  <div>
                    <div className="font-display font-bold text-sm">{c.title}</div>
                    <div className="text-xs text-muted">
                      {c.issuer} · {c.year}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => delCertMut.mutate(c.id)}
                    aria-label="Delete certification"
                    className="text-danger p-1 self-start"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Modals */}
      <Modal open={projModal} onClose={() => setProjModal(false)} title="Add Project">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addProjectMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input
            label="Project Title"
            value={projForm.title}
            onChange={(e) => setProjForm({ ...projForm, title: e.target.value })}
            required
          />
          <Input
            label="Tech Stack"
            value={projForm.tech_stack}
            onChange={(e) => setProjForm({ ...projForm, tech_stack: e.target.value })}
            placeholder="React, FastAPI, PostgreSQL"
          />
          <Textarea
            label="Description (include quantified impact)"
            value={projForm.description}
            onChange={(e) => setProjForm({ ...projForm, description: e.target.value })}
            required
          />
          <Input
            label="GitHub / Live Link"
            value={projForm.link}
            onChange={(e) => setProjForm({ ...projForm, link: e.target.value })}
          />
          <Button type="submit" loading={addProjectMut.isPending}>
            Save Project
          </Button>
        </form>
      </Modal>

      <Modal open={internModal} onClose={() => setInternModal(false)} title="Add Internship">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addInternMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input
            label="Company"
            value={internForm.company}
            onChange={(e) => setInternForm({ ...internForm, company: e.target.value })}
            required
          />
          <Input
            label="Role"
            value={internForm.role}
            onChange={(e) => setInternForm({ ...internForm, role: e.target.value })}
            required
          />
          <Input
            label="Duration (months)"
            type="number"
            min="1"
            max="36"
            value={internForm.duration_months}
            onChange={(e) => setInternForm({ ...internForm, duration_months: e.target.value })}
            required
          />
          <Textarea
            label="Key Contributions"
            value={internForm.description}
            onChange={(e) => setInternForm({ ...internForm, description: e.target.value })}
          />
          <Button type="submit" loading={addInternMut.isPending}>
            Save Internship
          </Button>
        </form>
      </Modal>

      <Modal open={certModal} onClose={() => setCertModal(false)} title="Add Certification">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addCertMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input
            label="Certification Title"
            value={certForm.title}
            onChange={(e) => setCertForm({ ...certForm, title: e.target.value })}
            required
          />
          <Input
            label="Issuer"
            value={certForm.issuer}
            onChange={(e) => setCertForm({ ...certForm, issuer: e.target.value })}
            required
          />
          <Input
            label="Year"
            type="number"
            value={certForm.year}
            onChange={(e) => setCertForm({ ...certForm, year: e.target.value })}
            required
          />
          <Input
            label="Credential Link"
            value={certForm.link}
            onChange={(e) => setCertForm({ ...certForm, link: e.target.value })}
          />
          <Button type="submit" loading={addCertMut.isPending}>
            Save Certification
          </Button>
        </form>
      </Modal>
    </div>
  );
};
