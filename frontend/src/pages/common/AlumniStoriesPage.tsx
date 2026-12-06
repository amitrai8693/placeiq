import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Award,
  Briefcase,
  ExternalLink,
  GraduationCap,
  Quote,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { apiFetch } from '../../lib/api';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Modal,
  SearchBar,
  Select,
  Skeleton,
  StatCard,
  Tabs,
} from '../../components/ui';
import { SourceAttribution, AlumniPhoto } from '../../components/timscdr/SourceBadge';

interface AlumniAchievementItem {
  id: number;
  achievement_title: string;
  organization: string;
  year_awarded: string;
  description: string;
  source_url: string;
}

interface AlumniProfileItem {
  id: number;
  full_name: string;
  passing_year: number | null;
  batch_label: string;
  current_company: string;
  current_designation: string;
  industry: string;
  category: string;
  public_profile_url: string;
  image_url: string;
  bio: string;
  achievements: AlumniAchievementItem[];
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

interface AlumniProfileDetail extends AlumniProfileItem {
  mentoring_sessions?: {
    id: string;
    title: string;
    category: string;
    organization: string;
    session_date: string;
    academic_year: string;
    source_url: string;
  }[];
  testimonials: {
    id: number;
    alumni_name: string;
    batch_label: string;
    role_company: string;
    testimonial_text: string;
    image_url?: string;
    source_url: string;
  }[];
}

interface AchievementStory {
  id: number;
  alumni_name: string;
  batch_label: string;
  achievement_title: string;
  organization: string;
  year_awarded: string;
  description: string;
  image_url?: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

interface TestimonialItem {
  id: number;
  alumni_name: string;
  batch_label: string;
  role_company: string;
  testimonial_text: string;
  image_url?: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  updated_at: string | null;
}

export const AlumniStoriesPage: React.FC = () => {
  const [tab, setTab] = useState('directory');
  const [q, setQ] = useState('');
  const [passingYear, setPassingYear] = useState('');
  const [companyFilter, setCompanyFilter] = useState('');
  const [designationFilter, setDesignationFilter] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(39);

  const [storiesQ, setStoriesQ] = useState('');
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);

  const directoryQ = useQuery({
    queryKey: ['timscdr-alumni', q, passingYear, companyFilter, designationFilter, page, pageSize],
    queryFn: () => {
      const sp = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (q.trim()) sp.set('q', q.trim());
      if (passingYear) sp.set('passing_year', passingYear);
      if (companyFilter) sp.set('company', companyFilter);
      if (designationFilter) sp.set('designation', designationFilter);
      return apiFetch<{
        total: number;
        page: number;
        page_size: number;
        facets: {
          passing_years: number[];
          companies: string[];
          designations: string[];
          industries: string[];
        };
        items: AlumniProfileItem[];
      }>(`/timscdr/alumni?${sp.toString()}`);
    },
  });

  const storiesQry = useQuery({
    queryKey: ['timscdr-stories', storiesQ],
    queryFn: () => {
      const sp = new URLSearchParams();
      if (storiesQ.trim()) sp.set('q', storiesQ.trim());
      return apiFetch<{
        achievements: AchievementStory[];
        testimonials: TestimonialItem[];
      }>(`/timscdr/stories?${sp.toString()}`);
    },
  });

  const detailQ = useQuery({
    queryKey: ['timscdr-alumni-detail', selectedProfileId],
    enabled: selectedProfileId !== null,
    queryFn: () => apiFetch<AlumniProfileDetail>(`/timscdr/alumni/${selectedProfileId}`),
  });

  const totalPages = Math.max(1, Math.ceil((directoryQ.data?.total || 0) / pageSize));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="highlight">TIMSCDR Alumni Hub</Badge>
            <Badge variant="success">Public & Portal Verified</Badge>
          </div>
          <h1 className="font-display font-extrabold text-3xl text-ink">
            Alumni Directory & Success Stories
          </h1>
          <p className="text-sm text-muted max-w-2xl mt-1">
            Explore Distinguished & Notable TIMSCDR alumni across cohorts, official Alumni Association leadership, career achievements, and full alumni testimonials. Private personal contact data is never exposed.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div onClick={() => setTab('directory')} className="cursor-pointer">
          <StatCard
            label="Distinguished & Notable Alumni"
            value={directoryQ.data?.total ?? 0}
            delta="Verified profiles"
            icon={<GraduationCap className="w-4 h-4" />}
            highlight
          />
        </div>
        <div onClick={() => setTab('achievements')} className="cursor-pointer">
          <StatCard
            label="Achievements & Leadership"
            value={storiesQry.data?.achievements.length ?? 0}
            delta="View Awards & Committee →"
            icon={<Award className="w-4 h-4" />}
          />
        </div>
        <div onClick={() => setTab('testimonials')} className="cursor-pointer">
          <StatCard
            label="Alumni Testimonials"
            value={storiesQry.data?.testimonials.length ?? 0}
            delta="View Full Quotes →"
            icon={<Quote className="w-4 h-4" />}
          />
        </div>
      </div>

      <Tabs
        activeId={tab}
        onChange={setTab}
        items={[
          { id: 'directory', label: 'Alumni Directory', badge: directoryQ.data?.total ?? 0 },
          { id: 'achievements', label: 'Success Stories & Achievements', badge: storiesQry.data?.achievements.length ?? 0 },
          { id: 'testimonials', label: 'Testimonials', badge: storiesQry.data?.testimonials.length ?? 0 },
        ]}
      />

      {/* TAB 1: ALUMNI DIRECTORY */}
      {tab === 'directory' && (
        <div className="space-y-4">
          <Card className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            <SearchBar
              value={q}
              onChange={(v) => {
                setQ(v);
                setPage(1);
              }}
              placeholder="Search name, company, or role..."
            />
            <Select
              value={passingYear}
              onChange={(e) => {
                setPassingYear(e.target.value);
                setPage(1);
              }}
              options={[
                { value: '', label: 'All Passing Years' },
                ...(directoryQ.data?.facets.passing_years || []).map((yr) => ({
                  value: String(yr),
                  label: `Class of ${yr}`,
                })),
              ]}
            />
            <Select
              value={companyFilter}
              onChange={(e) => {
                setCompanyFilter(e.target.value);
                setPage(1);
              }}
              options={[
                { value: '', label: 'All Companies' },
                ...(directoryQ.data?.facets.companies || []).map((c) => ({ value: c, label: c })),
              ]}
            />
            <Select
              value={designationFilter}
              onChange={(e) => {
                setDesignationFilter(e.target.value);
                setPage(1);
              }}
              options={[
                { value: '', label: 'All Designations' },
                ...(directoryQ.data?.facets.designations || []).map((d) => ({ value: d, label: d })),
              ]}
            />
          </Card>

          {directoryQ.isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <Skeleton key={i} className="h-48" />
              ))}
            </div>
          ) : (directoryQ.data?.items || []).length === 0 ? (
            <EmptyState
              title="No matching alumni profiles"
              description="Try adjusting your passing year, company, or designation filter."
              action={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setQ('');
                    setPassingYear('');
                    setCompanyFilter('');
                    setDesignationFilter('');
                    setPage(1);
                  }}
                >
                  Clear All Filters
                </Button>
              }
            />
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {(directoryQ.data?.items || []).map((al) => (
                  <Card
                    key={al.id}
                    interactive
                    onClick={() => setSelectedProfileId(al.id)}
                    className="cursor-pointer flex flex-col justify-between gap-3"
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-3">
                          <AlumniPhoto src={al.image_url} alt={al.full_name} sizeClass="w-16 h-16" />
                          <div>
                            <h3 className="font-display font-extrabold text-base leading-tight">
                              {al.full_name}
                            </h3>
                            <p className="text-xs font-semibold text-muted">{al.batch_label}</p>
                            <Badge variant="neutral" className="mt-1">
                              {al.industry}
                            </Badge>
                          </div>
                        </div>
                      </div>

                      <div className="pt-1 space-y-1">
                        <div className="flex items-center gap-1.5 text-sm font-bold text-ink">
                          <Briefcase className="w-3.5 h-3.5 text-accent shrink-0" />
                          <span>{al.current_designation}</span>
                        </div>
                        <p className="text-xs font-semibold text-muted pl-5">
                          @ {al.current_company}
                        </p>
                        {al.bio && (
                          <p className="text-xs text-muted line-clamp-2 pt-1">
                            {al.bio}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="space-y-2 pt-2 border-t border-ink/15">
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="accent">{al.category}</Badge>
                        <span className="text-xs font-bold text-accent">View Profile →</span>
                      </div>
                      <SourceAttribution
                        sourceUrl={al.source_url}
                        sourceTitle="TIMSCDR Official Directory"
                        verificationStatus={al.verification_status}
                        compact
                      />
                    </div>
                  </Card>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <span className="text-xs font-semibold text-muted">
                  Showing {(directoryQ.data?.items || []).length} of {directoryQ.data?.total ?? 0} verified alumni (Page {page} of {totalPages})
                </span>
                <div className="flex items-center gap-2">
                  <select
                    aria-label="Profiles per page"
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setPage(1);
                    }}
                    className="min-h-[38px] rounded-[12px] bg-surface px-2.5 py-1 text-xs font-bold nb-border"
                  >
                    <option value={12}>12 / page</option>
                    <option value={24}>24 / page</option>
                    <option value={39}>Show All (39+)</option>
                  </select>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: ACHIEVEMENTS & LEADERSHIP */}
      {tab === 'achievements' && (
        <div className="space-y-4">
          <SearchBar
            value={storiesQ}
            onChange={setStoriesQ}
            placeholder="Filter achievements or Governing Committee roles..."
          />
          {storiesQry.isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-40" />)}
            </div>
          ) : (storiesQry.data?.achievements || []).length === 0 ? (
            <EmptyState
              title="No matching achievements"
              description="Clear search filters to view all distinguished alumni achievements."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(storiesQry.data?.achievements || []).map((ach) => (
                <Card key={ach.id} className="flex flex-col justify-between gap-3">
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-3">
                        {ach.image_url && (
                          <AlumniPhoto src={ach.image_url} alt={ach.alumni_name} sizeClass="w-12 h-12" />
                        )}
                        <div>
                          <div className="flex flex-wrap items-center gap-1.5 mb-1">
                            <Badge variant="highlight">
                              <Sparkles className="w-3 h-3" />
                              {ach.year_awarded}
                            </Badge>
                            <Badge variant="neutral">{ach.batch_label}</Badge>
                          </div>
                          <h3 className="font-display font-extrabold text-base">{ach.achievement_title}</h3>
                        </div>
                      </div>
                    </div>
                    <p className="text-xs font-bold text-accent">
                      {ach.alumni_name} • {ach.organization}
                    </p>
                    <p className="text-xs text-muted">{ach.description}</p>
                  </div>
                  <SourceAttribution
                    sourceUrl={ach.source_url}
                    sourceTitle={ach.source_title}
                    verificationStatus={ach.verification_status}
                    updatedAt={ach.updated_at}
                    compact
                  />
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: TESTIMONIALS */}
      {tab === 'testimonials' && (
        <div className="space-y-4">
          <SearchBar
            value={storiesQ}
            onChange={setStoriesQ}
            placeholder="Search alumni testimonials by name, company, or quote..."
          />
          {storiesQry.isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-44" />)}
            </div>
          ) : (storiesQry.data?.testimonials || []).length === 0 ? (
            <EmptyState
              title="No matching testimonials"
              description="Try another keyword or clear search."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(storiesQry.data?.testimonials || []).map((t) => (
                <Card key={t.id} className="flex flex-col justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <AlumniPhoto src={t.image_url} alt={t.alumni_name} sizeClass="w-14 h-14" />
                        <div>
                          <h3 className="font-display font-extrabold text-base">{t.alumni_name}</h3>
                          <p className="text-xs font-bold text-accent">{t.role_company}</p>
                        </div>
                      </div>
                      <Badge variant="neutral">{t.batch_label}</Badge>
                    </div>
                    <blockquote className="text-sm text-ink leading-relaxed bg-surface-warm p-3 rounded-[12px] nb-border border-ink/20">
                      “{t.testimonial_text}”
                    </blockquote>
                  </div>
                  <SourceAttribution
                    sourceUrl={t.source_url}
                    sourceTitle={t.source_title}
                    verificationStatus={t.verification_status}
                    updatedAt={t.updated_at}
                    compact
                  />
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ALUMNI PROFILE MODAL */}
      <Modal
        open={selectedProfileId !== null}
        onClose={() => setSelectedProfileId(null)}
        title={detailQ.data?.full_name || 'Alumni Profile Details'}
        size="lg"
      >
        {detailQ.isLoading || !detailQ.data ? (
          <Skeleton className="h-48" />
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="highlight">{detailQ.data.batch_label}</Badge>
                <Badge variant="accent">{detailQ.data.industry}</Badge>
              </div>
              <a
                href={detailQ.data.public_profile_url || detailQ.data.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs font-bold text-accent hover:underline"
              >
                Official Source Page <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>

            <Card warm className="flex flex-col sm:flex-row items-start gap-4">
              <AlumniPhoto src={detailQ.data.image_url} alt={detailQ.data.full_name} sizeClass="w-24 h-24" />
              <div className="space-y-1">
                <p className="font-display font-extrabold text-base">
                  {detailQ.data.current_designation}
                </p>
                <p className="text-sm font-semibold text-ink">@ {detailQ.data.current_company}</p>
                <p className="text-xs text-muted pt-1">{detailQ.data.bio}</p>
              </div>
            </Card>

            <div className="space-y-2">
              <h4 className="font-display font-bold text-sm flex items-center gap-1.5">
                <UserCheck className="w-4 h-4 text-accent" />
                Official Achievements &amp; Leadership
              </h4>
              {detailQ.data.achievements.length > 0 ? (
                detailQ.data.achievements.map((a) => (
                  <Card key={a.id} padding="sm">
                    <div className="font-bold text-sm">{a.achievement_title}</div>
                    <div className="text-xs text-muted mt-0.5">{a.description}</div>
                  </Card>
                ))
              ) : (
                <Card warm padding="sm">
                  <div className="text-xs text-muted">
                    Not Publicly Available — No separate award or Governing Committee role listed for {detailQ.data.full_name} on official TIMSCDR pages.
                  </div>
                </Card>
              )}
            </div>

            {(detailQ.data.mentoring_sessions || []).length > 0 && (
              <div className="space-y-2">
                <h4 className="font-display font-bold text-sm flex items-center gap-1.5">
                  <Award className="w-4 h-4 text-accent" />
                  Alumni Mentorship, Guest Lectures &amp; Mock Interviews
                </h4>
                {(detailQ.data.mentoring_sessions || []).map((ms) => (
                  <Card key={ms.id} padding="sm" className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-bold text-sm">{ms.title}</div>
                      <div className="text-xs text-muted">
                        {ms.category} · {ms.organization} · {ms.session_date || ms.academic_year}
                      </div>
                    </div>
                    <a
                      href={ms.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs font-bold text-accent hover:underline"
                    >
                      Source ↗
                    </a>
                  </Card>
                ))}
              </div>
            )}

            {detailQ.data.testimonials.length > 0 && (
              <div className="space-y-2">
                <h4 className="font-display font-bold text-sm flex items-center gap-1.5">
                  <Quote className="w-4 h-4 text-accent" />
                  Verified Testimonial
                </h4>
                {detailQ.data.testimonials.map((t) => (
                  <blockquote
                    key={t.id}
                    className="text-xs leading-relaxed bg-surface-warm p-3 rounded-[12px] nb-border"
                  >
                    “{t.testimonial_text}”
                  </blockquote>
                ))}
              </div>
            )}

            <SourceAttribution
              sourceUrl={detailQ.data.source_url}
              sourceTitle={detailQ.data.source_title}
              verificationStatus={detailQ.data.verification_status}
              updatedAt={detailQ.data.updated_at}
            />
          </div>
        )}
      </Modal>
    </div>
  );
};
