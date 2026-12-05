import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, Printer } from 'lucide-react';
import { Badge, Button, Card, Input, Skeleton, Tabs, Textarea } from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';
import { StudentProfile } from '../../types/student';

export const ResumeBuilderPage: React.FC = () => {
  const { showToast } = useToast();
  const { data: profile, isLoading } = useQuery<StudentProfile>({
    queryKey: ['student-profile'],
    queryFn: () => apiFetch<StudentProfile>('/students/me'),
  });

  const [template, setTemplate] = useState<'classic' | 'modern' | 'executive'>('classic');
  const [summary, setSummary] = useState('');
  const [fullName, setFullName] = useState('');
  const [targetRole, setTargetRole] = useState('');
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (profile) {
      setFullName(profile.name);
      setTargetRole(profile.target_role);
      setSummary(profile.about);
    }
  }, [profile]);

  const handleExportPdf = async () => {
    if (!profile) return;
    setDownloading(true);
    try {
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/resumes/export-pdf`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          template,
          full_name: fullName,
          email: profile.email,
          phone: profile.phone,
          github_url: profile.github_url,
          linkedin_url: profile.linkedin_url,
          target_role: targetRole,
          summary,
          branch: profile.branch,
          passout_year: profile.passout_year,
          cgpa: profile.cgpa,
          tenth_pct: profile.tenth_pct,
          twelfth_pct: profile.twelfth_pct,
          skills: profile.skills.map((s) => s.skill_name),
          projects: profile.projects,
          internships: profile.internships,
          certifications: profile.certifications,
        }),
      });
      if (!res.ok) throw new Error('Failed to generate ATS PDF');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${fullName.replace(/\s+/g, '_')}_ATS_Resume.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('ATS-friendly PDF downloaded!', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'PDF export failed', 'error');
    } finally {
      setDownloading(false);
    }
  };

  if (isLoading || !profile) {
    return <Skeleton className="h-96 w-full" />;
  }

  const accentHex =
    template === 'executive' ? '#C8173F' : template === 'modern' ? '#1E3A8A' : '#111111';

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3 no-print">
        <div>
          <h1 className="text-3xl font-display font-extrabold">ATS Resume Builder</h1>
          <p className="text-sm text-muted mt-1">
            Single-column, standard-heading ATS templates synced live from your profile.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => window.print()} icon={<Printer className="w-4 h-4" />}>
            Print
          </Button>
          <Button
            variant="primary"
            onClick={handleExportPdf}
            loading={downloading}
            icon={<Download className="w-4 h-4" />}
          >
            Export ATS PDF
          </Button>
        </div>
      </div>

      <div className="no-print">
        <Tabs
          activeId={template}
          onChange={(id) => setTemplate(id as 'classic' | 'modern' | 'executive')}
          items={[
            { id: 'classic', label: '1. Classic Academic' },
            { id: 'modern', label: '2. Modern Minimalist' },
            { id: 'executive', label: '3. Executive Tech' },
          ]}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <Card className="lg:col-span-5 flex flex-col gap-4 no-print">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-display font-extrabold">Customize Resume</h2>
            <Badge variant="highlight">Single-Column ATS</Badge>
          </div>
          <Input label="Display Name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          <Input label="Target Role" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
          <Textarea
            label="Professional Summary"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            rows={4}
          />
          <div className="p-3.5 rounded-card bg-surface-warm nb-border text-xs text-muted">
            Skills ({profile.skills.length}), Projects ({profile.projects.length}), Internships ({profile.internships.length}), and Certifications ({profile.certifications.length}) are synced automatically from your Profile & Skills page.
          </div>
        </Card>

        {/* Live Single-Column ATS Preview */}
        <div className="lg:col-span-7 bg-white text-[#111111] nb-border nb-shadow-md rounded-panel p-6 sm:p-8 font-sans">
          <div className="border-b-2 pb-3 mb-4" style={{ borderColor: accentHex }}>
            <h2 className="text-2xl font-display font-extrabold tracking-tight" style={{ color: accentHex }}>
              {fullName}
            </h2>
            <p className="text-xs text-[#333333] mt-1">
              {[profile.email, profile.phone, profile.linkedin_url, profile.github_url]
                .filter(Boolean)
                .join('  |  ')}
            </p>
            {targetRole && (
              <p className="text-xs font-bold mt-1 text-[#111111]">Target Role: {targetRole}</p>
            )}
          </div>

          {summary && (
            <section className="mb-4">
              <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
                Professional Summary
              </h3>
              <p className="text-sm leading-relaxed text-[#222222]">{summary}</p>
            </section>
          )}

          <section className="mb-4">
            <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
              Education
            </h3>
            <p className="text-sm font-semibold">
              {profile.program} ({profile.branch}) · Passout {profile.passout_year} — CGPA: {profile.cgpa.toFixed(2)}/10.0
            </p>
            <p className="text-xs text-[#444444]">
              Class XII: {profile.twelfth_pct}% | Class X: {profile.tenth_pct}%
            </p>
          </section>

          {profile.skills.length > 0 && (
            <section className="mb-4">
              <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
                Technical Skills
              </h3>
              <p className="text-sm text-[#222222]">
                {profile.skills.map((s) => s.skill_name).join(', ')}
              </p>
            </section>
          )}

          {profile.internships.length > 0 && (
            <section className="mb-4">
              <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
                Experience & Internships
              </h3>
              <div className="flex flex-col gap-2">
                {profile.internships.map((i) => (
                  <div key={i.id}>
                    <div className="text-sm font-bold">
                      {i.role} — {i.company} ({i.duration_months} mos)
                    </div>
                    {i.description && <p className="text-xs text-[#333333]">• {i.description}</p>}
                  </div>
                ))}
              </div>
            </section>
          )}

          {profile.projects.length > 0 && (
            <section className="mb-4">
              <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
                Projects
              </h3>
              <div className="flex flex-col gap-2">
                {profile.projects.map((p) => (
                  <div key={p.id}>
                    <div className="text-sm font-bold">
                      {p.title}{' '}
                      {p.tech_stack && (
                        <span className="font-normal text-xs text-[#555555]">({p.tech_stack})</span>
                      )}
                    </div>
                    {p.description && <p className="text-xs text-[#333333]">• {p.description}</p>}
                  </div>
                ))}
              </div>
            </section>
          )}

          {profile.certifications.length > 0 && (
            <section>
              <h3 className="text-xs font-display font-extrabold uppercase tracking-wider mb-1" style={{ color: accentHex }}>
                Certifications
              </h3>
              <ul className="text-xs text-[#222222] list-disc pl-4">
                {profile.certifications.map((c) => (
                  <li key={c.id}>
                    <span className="font-semibold">{c.title}</span> — {c.issuer} ({c.year})
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </div>
  );
};
