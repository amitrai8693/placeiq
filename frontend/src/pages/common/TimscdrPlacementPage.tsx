import React, { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import {
  Award,
  Building2,
  ExternalLink,
  FileText,
  Info,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';
import { apiFetch } from '../../lib/api';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  SearchBar,
  Select,
  Skeleton,
  StatCard,
  Tabs,
} from '../../components/ui';
import { SourceAttribution } from '../../components/timscdr/SourceBadge';

interface OverviewResponse {
  total_cohorts: number;
  total_cohort_rows: number;
  confirmed_placements: number;
  final_placements: number;
  internship_only: number;
  confirmed_recruiters: number;
  distinguished_alumni_count: number;
  achievements_count: number;
  testimonials_count: number;
  activities_count: number;
  training_sessions_count: number;
  documents_count: number;
  highest_package_display: string;
  average_package_display: string;
  salary_disclosure_note: string;
  recruiter_logo_policy: string;
  last_synced_at: string | null;
}

interface PlacementStatItem {
  id: number;
  batch_label: string;
  passing_year: number;
  program: string;
  total_students: number;
  placed_count: number;
  internship_only_count: number;
  confirmed_total_count: number;
  on_campus_count: number;
  off_campus_count: number;
  unique_recruiters_count: number;
  confirmation_rate_pct: number;
  highest_package_display: string;
  average_package_display: string;
  official_report_url: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

interface PlacementRecordItem {
  id: number;
  batch_label: string;
  passing_year: number;
  student_name: string;
  discipline: string;
  placement_type: string;
  category: string;
  employer_name: string;
  role_title: string;
  package_display: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

interface RecruiterItem {
  id: number;
  company_name: string;
  industry: string;
  has_confirmed_hires: boolean;
  confirmed_hires_count: number;
  confirmed_batches: string[];
  notes: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

interface OfficialDocItem {
  id: number;
  title: string;
  document_type: string;
  batch_label: string;
  file_url: string;
  summary: string;
  page_count: number | null;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

export const TimscdrPlacementPage: React.FC = () => {
  const [tab, setTab] = useState('overview');
  const [recQ, setRecQ] = useState('');
  const [batchFilter, setBatchFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [recPage, setRecPage] = useState(1);

  const [companyQ, setCompanyQ] = useState('');
  const [companyBatch, setCompanyBatch] = useState('');
  const [companyPage, setCompanyPage] = useState(1);

  const overviewQ = useQuery({
    queryKey: ['timscdr-overview'],
    queryFn: () => apiFetch<OverviewResponse>('/timscdr/overview'),
  });

  const statsQ = useQuery({
    queryKey: ['timscdr-stats'],
    queryFn: () => apiFetch<{ items: PlacementStatItem[] }>('/timscdr/placement-stats'),
  });

  const recordsQ = useQuery({
    queryKey: ['timscdr-records', recQ, batchFilter, categoryFilter, recPage],
    queryFn: () => {
      const sp = new URLSearchParams({
        page: String(recPage),
        page_size: '15',
      });
      if (recQ.trim()) sp.set('q', recQ.trim());
      if (batchFilter) sp.set('batch_label', batchFilter);
      if (categoryFilter) sp.set('category', categoryFilter);
      return apiFetch<{
        total: number;
        page: number;
        page_size: number;
        facets: { batches: string[]; categories: string[]; top_employers: { employer_name: string; count: number }[] };
        items: PlacementRecordItem[];
      }>(`/timscdr/placement-records?${sp.toString()}`);
    },
  });

  const recruitersQ = useQuery({
    queryKey: ['timscdr-recruiters', companyQ, companyBatch, companyPage],
    queryFn: () => {
      const sp = new URLSearchParams({
        page: String(companyPage),
        page_size: '18',
      });
      if (companyQ.trim()) sp.set('q', companyQ.trim());
      if (companyBatch) sp.set('batch_label', companyBatch);
      return apiFetch<{
        total: number;
        page: number;
        page_size: number;
        items: RecruiterItem[];
      }>(`/timscdr/recruiters?${sp.toString()}`);
    },
  });

  const docsQ = useQuery({
    queryKey: ['timscdr-docs'],
    queryFn: () => apiFetch<{ items: OfficialDocItem[] }>('/timscdr/documents'),
  });

  const batchChartData = useMemo(() => {
    return [...(statsQ.data?.items || [])]
      .sort((a, b) => a.passing_year - b.passing_year)
      .map((s) => ({
        batch: s.batch_label,
        Placed: s.placed_count,
        Internship: s.internship_only_count,
        TotalCohort: s.total_students,
      }));
  }, [statsQ.data]);

  const topRecruitersChart = useMemo(() => {
    return (recordsQ.data?.facets.top_employers || []).slice(0, 10).map((e) => ({
      company: e.employer_name.length > 16 ? `${e.employer_name.slice(0, 15)}…` : e.employer_name,
      fullName: e.employer_name,
      Hires: e.count,
    }));
  }, [recordsQ.data]);

  const totalRecordPages = Math.max(1, Math.ceil((recordsQ.data?.total || 0) / 15));
  const totalCompanyPages = Math.max(1, Math.ceil((recruitersQ.data?.total || 0) / 18));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="highlight">Official TIMSCDR Records</Badge>
            <Badge variant="success">
              <ShieldCheck className="w-3 h-3" />
              Source-Verified PDFs
            </Badge>
          </div>
          <h1 className="font-display font-extrabold text-3xl text-ink">
            TIMSCDR Placement Intelligence Hub
          </h1>
          <p className="text-sm text-muted max-w-2xl mt-1">
            Authentic placement statistics, student-by-student confirmed company outcomes, verified hiring recruiters, and downloadable official batch PDFs from timscdrmumbai.in.
          </p>
        </div>
        {overviewQ.data?.last_synced_at && (
          <div className="text-xs font-semibold text-muted bg-surface px-3.5 py-2 rounded-[14px] nb-border nb-shadow-sm">
            Last Synced: {new Date(overviewQ.data.last_synced_at).toLocaleString()}
          </div>
        )}
      </div>

      {/* KPI Row */}
      {overviewQ.isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            label="Official MCA Batches"
            value={overviewQ.data?.total_cohorts ?? 0}
            delta="2013-2016 to 2023-2025"
            icon={<Award className="w-4 h-4" />}
            highlight
          />
          <StatCard
            label="Confirmed Placements & Internships"
            value={overviewQ.data?.confirmed_placements ?? 0}
            delta={`${overviewQ.data?.total_cohort_rows ?? 0} student rows audited`}
            deltaTone="positive"
            icon={<Users className="w-4 h-4" />}
          />
          <StatCard
            label="Confirmed Recruiters"
            value={overviewQ.data?.confirmed_recruiters ?? 0}
            delta="Verified from PDFs"
            icon={<Building2 className="w-4 h-4" />}
          />
          <StatCard
            label="Disclosed Salary Packages"
            value="Not Publicly Available"
            delta="Zero fabricated figures"
            icon={<TrendingUp className="w-4 h-4" />}
          />
        </div>
      )}

      {/* Transparency Notice */}
      {overviewQ.data && (
        <Card warm className="flex items-start gap-3">
          <Info className="w-5 h-5 text-accent shrink-0 mt-0.5" />
          <div className="text-xs text-ink space-y-1">
            <p className="font-bold">Data Accuracy & Privacy Guarantee</p>
            <p className="text-muted">
              {overviewQ.data.salary_disclosure_note} {overviewQ.data.recruiter_logo_policy} Student serial numbers and middle/parent names from source PDFs have been omitted for privacy.
            </p>
          </div>
        </Card>
      )}

      {/* Navigation Tabs */}
      <Tabs
        activeId={tab}
        onChange={setTab}
        items={[
          { id: 'overview', label: 'Analytics & Batch Stats', badge: statsQ.data?.items.length ?? 0 },
          { id: 'records', label: 'Placement Records', badge: recordsQ.data?.total ?? 0 },
          { id: 'recruiters', label: 'Recruiter Directory', badge: recruitersQ.data?.total ?? 0 },
          { id: 'documents', label: 'Official Reports', badge: docsQ.data?.items.length ?? 0 },
        ]}
      />

      {/* TAB 1: ANALYTICS & BATCH STATS */}
      {tab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h2 className="font-display font-extrabold text-lg mb-1">
                Batch-Wise Confirmed Outcomes
              </h2>
              <p className="text-xs text-muted mb-4">
                Verified Final Placements + Internships extracted directly from TIMSCDR official batch PDFs.
              </p>
              {statsQ.isLoading ? (
                <Skeleton className="h-72" />
              ) : (
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={batchChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                      <XAxis dataKey="batch" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="Placed" stackId="a" fill="#2563EB" name="Final Placement" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="Internship" stackId="a" fill="#FACC15" name="Internship Only" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card>
              <h2 className="font-display font-extrabold text-lg mb-1">
                Top Hiring Recruiters (All Batches Combined)
              </h2>
              <p className="text-xs text-muted mb-4">
                Derived strictly from confirmed student placements in official TIMSCDR PDFs (never inferred from logos).
              </p>
              {recordsQ.isLoading ? (
                <Skeleton className="h-72" />
              ) : (
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={topRecruitersChart} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                      <XAxis type="number" tick={{ fontSize: 11 }} />
                      <YAxis dataKey="company" type="category" width={115} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="Hires" fill="#16A34A" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>

          <Card>
            <h2 className="font-display font-extrabold text-lg mb-3">
              Batch-Wise Placement Summary Table
            </h2>
            {statsQ.isLoading ? (
              <Skeleton className="h-64" />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse">
                  <thead>
                    <tr className="border-b-2 border-ink bg-surface-warm text-left font-display text-xs uppercase">
                      <th className="py-2.5 px-3">MCA Batch</th>
                      <th className="py-2.5 px-3">Cohort Size</th>
                      <th className="py-2.5 px-3">Final Placed</th>
                      <th className="py-2.5 px-3">Internship Only</th>
                      <th className="py-2.5 px-3">Confirmed Total</th>
                      <th className="py-2.5 px-3">Recruiters</th>
                      <th className="py-2.5 px-3">Avg / Highest LPA</th>
                      <th className="py-2.5 px-3">Official Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(statsQ.data?.items || []).map((row) => (
                      <tr key={row.id} className="border-b border-ink/15 hover:bg-surface-warm/50">
                        <td className="py-2.5 px-3 font-display font-bold">{row.batch_label}</td>
                        <td className="py-2.5 px-3">{row.total_students}</td>
                        <td className="py-2.5 px-3 font-semibold text-accent">{row.placed_count}</td>
                        <td className="py-2.5 px-3">{row.internship_only_count}</td>
                        <td className="py-2.5 px-3 font-bold">
                          {row.confirmed_total_count} ({row.confirmation_rate_pct}%)
                        </td>
                        <td className="py-2.5 px-3">{row.unique_recruiters_count}</td>
                        <td className="py-2.5 px-3 text-xs text-muted">
                          {row.average_package_display}
                        </td>
                        <td className="py-2.5 px-3">
                          <a
                            href={row.official_report_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-bold text-accent hover:underline"
                          >
                            PDF <ExternalLink className="w-3 h-3" />
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 2: PLACEMENT RECORDS */}
      {tab === 'records' && (
        <div className="space-y-4">
          <Card className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="md:col-span-2">
              <SearchBar
                value={recQ}
                onChange={(v) => {
                  setRecQ(v);
                  setRecPage(1);
                }}
                placeholder="Search student or confirmed employer (e.g. Capgemini, Accenture)..."
              />
            </div>
            <Select
              value={batchFilter}
              onChange={(e) => {
                setBatchFilter(e.target.value);
                setRecPage(1);
              }}
              options={[
                { value: '', label: 'All Batches' },
                ...(recordsQ.data?.facets.batches || []).map((b) => ({ value: b, label: `Batch ${b}` })),
              ]}
            />
            <Select
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setRecPage(1);
              }}
              options={[
                { value: '', label: 'All Placement Types' },
                { value: 'Final Placement', label: 'Final Placement' },
                { value: 'Internship Only', label: 'Internship Only' },
              ]}
            />
          </Card>

          {recordsQ.isLoading ? (
            <Skeleton className="h-80" />
          ) : (recordsQ.data?.items || []).length === 0 ? (
            <EmptyState
              title="No matching placement records"
              description="Try clearing your batch or employer search filters."
            />
          ) : (
            <Card>
              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse">
                  <thead>
                    <tr className="border-b-2 border-ink bg-surface-warm text-left font-display text-xs uppercase">
                      <th className="py-2.5 px-3">Student</th>
                      <th className="py-2.5 px-3">Batch</th>
                      <th className="py-2.5 px-3">Confirmed Employer</th>
                      <th className="py-2.5 px-3">Category</th>
                      <th className="py-2.5 px-3">Role / Package</th>
                      <th className="py-2.5 px-3">Source Attribution</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(recordsQ.data?.items || []).map((r) => (
                      <tr key={r.id} className="border-b border-ink/15 hover:bg-surface-warm/40">
                        <td className="py-2.5 px-3 font-semibold">{r.student_name}</td>
                        <td className="py-2.5 px-3 whitespace-nowrap">{r.batch_label}</td>
                        <td className="py-2.5 px-3 font-display font-bold text-ink">{r.employer_name}</td>
                        <td className="py-2.5 px-3">
                          <Badge variant={r.category === 'Final Placement' ? 'accent' : 'highlight'}>
                            {r.category}
                          </Badge>
                        </td>
                        <td className="py-2.5 px-3 text-xs text-muted">
                          <div>{r.role_title}</div>
                          <div>Package: {r.package_display}</div>
                        </td>
                        <td className="py-2.5 px-3">
                          <SourceAttribution
                            sourceUrl={r.source_url}
                            sourceTitle={r.source_title}
                            verificationStatus={r.verification_status}
                            compact
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-4 mt-4 border-t-2 border-ink/15">
                <span className="text-xs font-semibold text-muted">
                  Showing page {recPage} of {totalRecordPages} ({recordsQ.data?.total ?? 0} verified rows)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={recPage <= 1}
                    onClick={() => setRecPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={recPage >= totalRecordPages}
                    onClick={() => setRecPage((p) => Math.min(totalRecordPages, p + 1))}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* TAB 3: RECRUITER DIRECTORY */}
      {tab === 'recruiters' && (
        <div className="space-y-4">
          <Card className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="md:col-span-2">
              <SearchBar
                value={companyQ}
                onChange={(v) => {
                  setCompanyQ(v);
                  setCompanyPage(1);
                }}
                placeholder="Search confirmed hiring companies..."
              />
            </div>
            <Select
              value={companyBatch}
              onChange={(e) => {
                setCompanyBatch(e.target.value);
                setCompanyPage(1);
              }}
              options={[
                { value: '', label: 'All Batches' },
                ...(recordsQ.data?.facets.batches || []).map((b) => ({ value: b, label: `Hired in ${b}` })),
              ]}
            />
          </Card>

          {recruitersQ.isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <Skeleton key={i} className="h-36" />
              ))}
            </div>
          ) : (recruitersQ.data?.items || []).length === 0 ? (
            <EmptyState
              title="No recruiters match your query"
              description="Try another company name or clear the batch filter."
            />
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {(recruitersQ.data?.items || []).map((rec) => (
                  <Card key={rec.id} className="flex flex-col justify-between gap-3">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="font-display font-extrabold text-base text-ink">
                          {rec.company_name}
                        </h3>
                        <Badge variant="highlight">
                          {rec.confirmed_hires_count} hire{rec.confirmed_hires_count === 1 ? '' : 's'}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted mt-1">
                        Industry: {rec.industry}
                      </p>
                      <div className="flex flex-wrap gap-1 mt-2">
                        {rec.confirmed_batches.slice(0, 4).map((b) => (
                          <Badge key={b} variant="neutral">
                            {b}
                          </Badge>
                        ))}
                        {rec.confirmed_batches.length > 4 && (
                          <Badge variant="neutral">+{rec.confirmed_batches.length - 4} more</Badge>
                        )}
                      </div>
                    </div>
                    <SourceAttribution
                      sourceUrl={rec.source_url}
                      sourceTitle="Batch Placement PDF"
                      verificationStatus={rec.verification_status}
                      compact
                    />
                  </Card>
                ))}
              </div>
              <div className="flex items-center justify-between pt-2">
                <span className="text-xs font-semibold text-muted">
                  Page {companyPage} of {totalCompanyPages} ({recruitersQ.data?.total ?? 0} confirmed companies)
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={companyPage <= 1}
                    onClick={() => setCompanyPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={companyPage >= totalCompanyPages}
                    onClick={() => setCompanyPage((p) => Math.min(totalCompanyPages, p + 1))}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 4: OFFICIAL REPORTS */}
      {tab === 'documents' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {docsQ.isLoading ? (
            [1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-36" />)
          ) : (
            (docsQ.data?.items || []).map((doc) => (
              <Card key={doc.id} className="flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileText className="w-5 h-5 text-accent shrink-0" />
                      <h3 className="font-display font-extrabold text-base">{doc.title}</h3>
                    </div>
                    <Badge variant="neutral">{doc.document_type}</Badge>
                  </div>
                  <p className="text-xs text-muted mt-2">{doc.summary}</p>
                  {doc.page_count && (
                    <p className="text-xs font-semibold mt-1">Pages: {doc.page_count}</p>
                  )}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-ink/15">
                  <SourceAttribution
                    sourceUrl={doc.source_url}
                    sourceTitle="Archive Page"
                    verificationStatus={doc.verification_status}
                    compact
                  />
                  <a
                    href={doc.file_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[12px] bg-highlight text-[#111111] font-display font-bold text-xs nb-border nb-shadow-sm hover:brightness-105"
                  >
                    Open Official PDF <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </Card>
            ))
          )}
        </div>
      )}
    </div>
  );
};
