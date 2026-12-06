import React, { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  BarChart3,
  Bell,
  Building2,
  ChevronRight,
  Code2,
  ExternalLink,
  Globe,
  GraduationCap,
  Image as ImageIcon,
  Layers,
  Table as TableIcon,
  TrendingUp,
  UserCheck,
  Users,
} from 'lucide-react';
import { apiFetch } from '../../lib/api';
import { Badge, Button, Card, EmptyState, Modal, Skeleton, StatCard } from '../../components/ui';
import { SourceAttribution } from '../../components/timscdr/SourceBadge';

interface StatSeriesPoint {
  batch: string;
  status_note: string;
  max_salary_lpa: number;
  avg_salary_lpa: number;
  min_salary_lpa: number;
  companies_visited: number;
  batch_strength: number;
  internships_placed: number;
  final_placed: number;
}

interface AboutPlacementData {
  title: string;
  source_url: string;
  source_title: string;
  collected_at: string;
  verification_status: string;
  intro: {
    heading: string;
    image_url: string;
    image_alt: string;
    description: string;
  };
  categories_intro: string;
  categories: {
    number: string;
    title: string;
    description: string;
  }[];
  cell_roles_intro: string;
  cell_roles: {
    key: string;
    description: string;
  }[];
  process_intro: string;
  process_steps: {
    step: number;
    title: string;
  }[];
  process_notes: string[];
  statistics_heading: string;
  statistics_accuracy_note?: string;
  statistics_series?: StatSeriesPoint[];
  statistics_graphs: {
    image_url: string;
    alt: string;
  }[];
  recruiters_heading: string;
  recruiter_logos: {
    id: string;
    name: string;
    image_url: string;
  }[];
}

const ROLE_ICONS: Record<string, React.ReactNode> = {
  invite: <Globe className="w-6 h-6 text-accent" />,
  coordinate: <Users className="w-6 h-6 text-accent" />,
  facilitate: <Layers className="w-6 h-6 text-accent" />,
};

const STEP_ICONS: Record<number, React.ReactNode> = {
  1: <Users className="w-6 h-6 text-ink" />,
  2: <Bell className="w-6 h-6 text-ink" />,
  3: <Code2 className="w-6 h-6 text-ink" />,
  4: <UserCheck className="w-6 h-6 text-ink" />,
};

export const TimscdrAboutPlacementPage: React.FC = () => {
  const [zoomImg, setZoomImg] = useState<{ url: string; alt: string } | null>(null);
  const [selectedBatch, setSelectedBatch] = useState<string>('ALL');
  const [viewMode, setViewMode] = useState<'charts' | 'table'>('charts');

  const aboutQ = useQuery({
    queryKey: ['timscdr-about-placement'],
    queryFn: () => apiFetch<AboutPlacementData>('/timscdr/about-placement'),
  });

  const seriesAll = useMemo(() => aboutQ.data?.statistics_series || [], [aboutQ.data]);
  const visibleSeries = useMemo(
    () => (selectedBatch === 'ALL' ? seriesAll : seriesAll.filter((s) => s.batch === selectedBatch)),
    [seriesAll, selectedBatch]
  );

  const summaryKpis = useMemo(() => {
    if (visibleSeries.length === 0) {
      return null;
    }
    const peakMaxLpa = Math.max(...visibleSeries.map((s) => s.max_salary_lpa));
    const latest = visibleSeries[visibleSeries.length - 1];
    const totalCompaniesAcrossVisible = visibleSeries.reduce((acc, s) => acc + s.companies_visited, 0);
    return {
      peakMaxLpa,
      avgDisplay:
        visibleSeries.length === 1
          ? `${visibleSeries[0].avg_salary_lpa.toFixed(1)} LPA`
          : `${Math.min(...visibleSeries.map((s) => s.avg_salary_lpa)).toFixed(1)}–${Math.max(
              ...visibleSeries.map((s) => s.avg_salary_lpa)
            ).toFixed(1)} LPA`,
      companiesDisplay:
        visibleSeries.length === 1 ? `${visibleSeries[0].companies_visited}` : `${totalCompaniesAcrossVisible} visits`,
      companiesSub:
        visibleSeries.length === 1
          ? `Batch ${visibleSeries[0].batch}`
          : visibleSeries.map((s) => `${s.batch}: ${s.companies_visited}`).join(' · '),
      batchStrength: latest.batch_strength,
      placedDisplay:
        visibleSeries.length === 1
          ? `${visibleSeries[0].final_placed} / ${visibleSeries[0].batch_strength}`
          : visibleSeries.map((s) => `${s.batch}: ${s.final_placed}`).join(' · '),
    };
  }, [visibleSeries]);

  if (aboutQ.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-24" />
        <Skeleton className="h-72" />
        <Skeleton className="h-56" />
      </div>
    );
  }

  if (aboutQ.isError || !aboutQ.data) {
    return (
      <EmptyState
        title="Unable to load About Placement"
        description="Official TIMSCDR About Placement content could not be retrieved right now."
      />
    );
  }

  const data = aboutQ.data;

  return (
    <div className="space-y-6">
      {/* Header Band */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1.5">
            <Badge variant="highlight">Official TIMSCDR Page</Badge>
            <SourceAttribution
              sourceUrl={data.source_url}
              sourceTitle={data.source_title}
              verificationStatus={data.verification_status}
              updatedAt={data.collected_at}
              compact
            />
          </div>
          <h1 className="font-display font-extrabold text-3xl text-ink">{data.title}</h1>
        </div>
        <a
          href={data.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-[14px] bg-surface text-xs font-display font-bold text-accent nb-border nb-shadow-sm hover:bg-surface-warm"
        >
          View Original Official Page <ExternalLink className="w-3.5 h-3.5" />
        </a>
      </div>

      {/* Section 1: 2-Column Intro Grid */}
      <Card>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-center">
          <div className="overflow-hidden rounded-[16px] nb-border bg-surface-warm">
            <img
              src={data.intro.image_url}
              alt={data.intro.image_alt}
              referrerPolicy="no-referrer"
              className="w-full h-auto object-cover"
            />
          </div>
          <div className="space-y-3">
            <h2 className="font-display font-extrabold text-2xl text-ink">
              {data.intro.heading}
            </h2>
            <p className="text-sm sm:text-base text-ink leading-relaxed">
              {data.intro.description}
            </p>
          </div>
        </div>
      </Card>

      {/* Section 2: Placement Categories (01 / 02) */}
      <Card warm className="space-y-5">
        <p className="text-sm sm:text-base font-semibold text-center text-ink">
          {data.categories_intro}
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {data.categories.map((cat) => (
            <Card key={cat.number} className="space-y-2">
              <div className="inline-flex items-center justify-center w-10 h-10 rounded-[12px] bg-highlight text-[#111111] font-display font-extrabold text-lg nb-border">
                {cat.number}
              </div>
              <h3 className="font-display font-extrabold text-lg text-ink">{cat.title}</h3>
              <p className="text-sm text-muted leading-relaxed">{cat.description}</p>
            </Card>
          ))}
        </div>
      </Card>

      {/* Section 3: Training & Placement Cell Roles */}
      <Card className="space-y-5">
        <p className="text-sm sm:text-base font-semibold text-center text-ink max-w-3xl mx-auto">
          {data.cell_roles_intro}
        </p>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {data.cell_roles.map((role) => (
            <Card key={role.key} warm className="flex flex-col items-start gap-3">
              <div className="w-11 h-11 rounded-[12px] bg-surface nb-border nb-shadow-sm flex items-center justify-center">
                {ROLE_ICONS[role.key] || <Globe className="w-5 h-5 text-accent" />}
              </div>
              <p className="text-sm font-medium text-ink leading-relaxed">{role.description}</p>
            </Card>
          ))}
        </div>
      </Card>

      {/* Section 4: Placement Process Steps (1 -> 2 -> 3 -> 4) & Eligibility Notes */}
      <Card warm className="space-y-6">
        <p className="text-sm sm:text-base font-semibold text-center text-ink">
          {data.process_intro}
        </p>

        <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-center gap-3">
          {data.process_steps.map((st, idx) => (
            <React.Fragment key={st.step}>
              <Card className="flex-1 flex flex-col items-center text-center gap-2.5 py-5">
                <div className="relative w-12 h-12 rounded-[14px] bg-highlight nb-border flex items-center justify-center">
                  {STEP_ICONS[st.step]}
                  <span className="absolute -top-2 -right-2 w-6 h-6 rounded-pill bg-accent text-white text-xs font-display font-extrabold flex items-center justify-center nb-border">
                    {st.step}
                  </span>
                </div>
                <div className="font-display font-extrabold text-base text-ink">{st.title}</div>
              </Card>
              {idx < data.process_steps.length - 1 && (
                <div className="hidden lg:flex items-center justify-center text-ink shrink-0">
                  <ChevronRight className="w-6 h-6 stroke-[3]" />
                </div>
              )}
            </React.Fragment>
          ))}
        </div>

        <div className="max-w-4xl mx-auto space-y-3 text-sm text-ink leading-relaxed">
          {data.process_notes.map((note, idx) => (
            <p key={idx}>{note}</p>
          ))}
        </div>
      </Card>

      {/* Section 5: Interactive Digital PLACEMENT STATISTICS Dashboard */}
      <Card className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display font-extrabold text-xl tracking-wide text-ink">
              {data.statistics_heading}
            </h2>
            <p className="text-xs text-muted mt-0.5">
              MCA BATCH - 2023, 2024, 2025 · Official snapshot as on October, 2025 (Batch 2024 &amp; 2025 still in process)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Batch Filter Pills */}
            <div className="inline-flex flex-wrap gap-1.5 bg-surface-warm p-1 rounded-[14px] nb-border">
              {['ALL', ...seriesAll.map((s) => s.batch)].map((b) => (
                <button
                  key={b}
                  type="button"
                  onClick={() => setSelectedBatch(b)}
                  className={`px-3 py-1.5 rounded-[10px] text-xs font-display font-bold transition-colors ${
                    selectedBatch === b
                      ? 'bg-highlight text-[#111111] nb-border'
                      : 'text-ink hover:bg-surface'
                  }`}
                >
                  {b === 'ALL' ? 'All Batches' : `Batch ${b}`}
                </button>
              ))}
            </div>

            {/* Interactive Charts vs Table Switcher */}
            <div className="inline-flex gap-1 bg-surface-warm p-1 rounded-[14px] nb-border">
              <Button
                variant={viewMode === 'charts' ? 'primary' : 'ghost'}
                size="sm"
                icon={<BarChart3 className="w-3.5 h-3.5" />}
                onClick={() => setViewMode('charts')}
              >
                Charts
              </Button>
              <Button
                variant={viewMode === 'table' ? 'primary' : 'ghost'}
                size="sm"
                icon={<TableIcon className="w-3.5 h-3.5" />}
                onClick={() => setViewMode('table')}
              >
                Table
              </Button>
            </div>
          </div>
        </div>

        {/* Summary KPI Strip */}
        {summaryKpis && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <StatCard
              label="Peak Salary Disclosed"
              value={`${summaryKpis.peakMaxLpa.toFixed(1)} LPA`}
              delta={`Avg: ${summaryKpis.avgDisplay}`}
              icon={<TrendingUp className="w-4 h-4" />}
              highlight
            />
            <StatCard
              label="Companies Visited"
              value={summaryKpis.companiesDisplay}
              delta={summaryKpis.companiesSub}
              icon={<Building2 className="w-4 h-4" />}
            />
            <StatCard
              label="MCA Batch Strength"
              value={summaryKpis.batchStrength}
              delta="Students per cohort"
              icon={<Users className="w-4 h-4" />}
            />
            <StatCard
              label="Final Placed (As on Oct 2025)"
              value={selectedBatch === 'ALL' ? `${visibleSeries[0]?.final_placed ?? 0} (2023)` : summaryKpis.placedDisplay}
              delta={selectedBatch === 'ALL' ? summaryKpis.placedDisplay : visibleSeries[0]?.status_note}
              deltaTone="positive"
              icon={<GraduationCap className="w-4 h-4" />}
            />
          </div>
        )}

        {viewMode === 'charts' ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Graph 1: Average Salary Graph */}
            <Card warm className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-display font-extrabold text-base text-ink">
                    Average Salary Graph (LPA)
                  </h3>
                  <p className="text-xs text-muted">MCA BATCH - 2023, 2024, 2025 · Maximum, Average &amp; Minimum Salary</p>
                </div>
                {data.statistics_graphs[0] && (
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<ImageIcon className="w-3.5 h-3.5" />}
                    onClick={() =>
                      setZoomImg({
                        url: data.statistics_graphs[0].image_url,
                        alt: data.statistics_graphs[0].alt,
                      })
                    }
                  >
                    Original JPG
                  </Button>
                )}
              </div>
              <div className="h-72 w-full bg-white rounded-[12px] p-2 nb-border">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={visibleSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="batch" tick={{ fontSize: 12, fill: '#111111' }} />
                    <YAxis domain={[0, 12]} tick={{ fontSize: 11, fill: '#111111' }} unit=" LPA" />
                    <Tooltip formatter={(val: number) => `${val.toFixed(2)} LPA`} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="max_salary_lpa" name="Maximum Salary" fill="#4F81BC" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="avg_salary_lpa" name="Average Salary" fill="#C0504E" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="min_salary_lpa" name="Minimum Salary" fill="#9BBB58" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Graph 2: No. of Companies Visited */}
            <Card warm className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-display font-extrabold text-base text-ink">
                    No. of Companies Visited
                  </h3>
                  <p className="text-xs text-muted">Placement of Batch 2024 &amp; 2025 still in process</p>
                </div>
                {data.statistics_graphs[1] && (
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<ImageIcon className="w-3.5 h-3.5" />}
                    onClick={() =>
                      setZoomImg({
                        url: data.statistics_graphs[1].image_url,
                        alt: data.statistics_graphs[1].alt,
                      })
                    }
                  >
                    Original JPG
                  </Button>
                )}
              </div>
              <div className="h-72 w-full bg-white rounded-[12px] p-2 nb-border">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={visibleSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="batch" tick={{ fontSize: 12, fill: '#111111' }} />
                    <YAxis domain={[0, 60]} tick={{ fontSize: 11, fill: '#111111' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="companies_visited" name="No. of Companies Visited" fill="#993400" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Graph 3: Internship Graph as on October, 2025 */}
            <Card warm className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-display font-extrabold text-base text-ink">
                    Internship Graph as on October, 2025
                  </h3>
                  <p className="text-xs text-muted">Placement of MCA Batch 2024 &amp; 2025 are in process</p>
                </div>
                {data.statistics_graphs[2] && (
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<ImageIcon className="w-3.5 h-3.5" />}
                    onClick={() =>
                      setZoomImg({
                        url: data.statistics_graphs[2].image_url,
                        alt: data.statistics_graphs[2].alt,
                      })
                    }
                  >
                    Original JPG
                  </Button>
                )}
              </div>
              <div className="h-72 w-full bg-white rounded-[12px] p-2 nb-border">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={visibleSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="batch" tick={{ fontSize: 12, fill: '#111111' }} />
                    <YAxis domain={[0, 200]} tick={{ fontSize: 11, fill: '#111111' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="batch_strength" name="Batch Strength" fill="#993400" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="internships_placed" name="Total Placed (Internship)" fill="#808080" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Graph 4: Placement Graph as on October, 2025 */}
            <Card warm className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-display font-extrabold text-base text-ink">
                    Placement Graph as on October, 2025
                  </h3>
                  <p className="text-xs text-muted">Placement of MCA Batch 2024 &amp; 2025 are in process</p>
                </div>
                {data.statistics_graphs[3] && (
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<ImageIcon className="w-3.5 h-3.5" />}
                    onClick={() =>
                      setZoomImg({
                        url: data.statistics_graphs[3].image_url,
                        alt: data.statistics_graphs[3].alt,
                      })
                    }
                  >
                    Original JPG
                  </Button>
                )}
              </div>
              <div className="h-72 w-full bg-white rounded-[12px] p-2 nb-border">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={visibleSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="batch" tick={{ fontSize: 12, fill: '#111111' }} />
                    <YAxis domain={[0, 200]} tick={{ fontSize: 11, fill: '#111111' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="batch_strength" name="Batch Strength" fill="#00CCFF" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="final_placed" name="Total Placed" fill="#008001" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b-2 border-ink bg-surface-warm text-left font-display text-xs uppercase">
                  <th className="py-2.5 px-3">MCA Batch</th>
                  <th className="py-2.5 px-3">Max Salary (LPA)</th>
                  <th className="py-2.5 px-3">Avg Salary (LPA)</th>
                  <th className="py-2.5 px-3">Min Salary (LPA)</th>
                  <th className="py-2.5 px-3">Companies Visited</th>
                  <th className="py-2.5 px-3">Batch Strength</th>
                  <th className="py-2.5 px-3">Internship Placed</th>
                  <th className="py-2.5 px-3">Total Placed</th>
                  <th className="py-2.5 px-3">Status Note</th>
                </tr>
              </thead>
              <tbody>
                {visibleSeries.map((s) => (
                  <tr key={s.batch} className="border-b border-ink/15 hover:bg-surface-warm/40">
                    <td className="py-2.5 px-3 font-display font-bold">Batch {s.batch}</td>
                    <td className="py-2.5 px-3 font-semibold">{s.max_salary_lpa.toFixed(1)}</td>
                    <td className="py-2.5 px-3">{s.avg_salary_lpa.toFixed(1)}</td>
                    <td className="py-2.5 px-3">{s.min_salary_lpa.toFixed(1)}</td>
                    <td className="py-2.5 px-3 font-bold">{s.companies_visited}</td>
                    <td className="py-2.5 px-3">{s.batch_strength}</td>
                    <td className="py-2.5 px-3">{s.internships_placed}</td>
                    <td className="py-2.5 px-3 font-bold text-accent">{s.final_placed}</td>
                    <td className="py-2.5 px-3 text-xs text-muted">{s.status_note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data.statistics_accuracy_note && (
          <p className="text-xs text-muted bg-surface-warm p-3 rounded-[12px] nb-border border-ink/20">
            {data.statistics_accuracy_note}
          </p>
        )}
      </Card>

      {/* Section 6: Our Prominent Recruiters (5-column Logo Grid) */}
      <Card warm className="space-y-5">
        <h2 className="font-display font-extrabold text-xl text-center text-ink">
          {data.recruiters_heading}
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
          {data.recruiter_logos.map((logo) => (
            <div
              key={logo.id}
              className="bg-white rounded-[14px] p-3 nb-border flex items-center justify-center min-h-[84px]"
            >
              <img
                src={logo.image_url}
                alt={logo.name}
                referrerPolicy="no-referrer"
                loading="lazy"
                className="max-h-14 w-auto object-contain"
              />
            </div>
          ))}
        </div>
      </Card>

      {/* Lightbox Modal for Statistics Charts */}
      <Modal
        open={zoomImg !== null}
        onClose={() => setZoomImg(null)}
        title={zoomImg?.alt || 'Official Placement Graph'}
        size="xl"
      >
        {zoomImg && (
          <div className="bg-white rounded-[14px] p-3 nb-border flex justify-center">
            <img
              src={zoomImg.url}
              alt={zoomImg.alt}
              referrerPolicy="no-referrer"
              className="max-w-full max-h-[75vh] object-contain"
            />
          </div>
        )}
      </Modal>
    </div>
  );
};
