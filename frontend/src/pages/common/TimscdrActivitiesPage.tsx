import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Calendar, Mic2, Sparkles, Users } from 'lucide-react';
import { apiFetch } from '../../lib/api';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  SearchBar,
  Select,
  Skeleton,
  Tabs,
} from '../../components/ui';
import { SourceAttribution } from '../../components/timscdr/SourceBadge';

interface ActivityTrainingItem {
  record_kind: 'activity' | 'training';
  id: string;
  title: string;
  category: string;
  speaker_name: string;
  organization: string;
  event_date: string;
  description: string;
  source_url: string;
  source_title: string;
  academic_year: string;
  verification_status: string;
  updated_at: string | null;
}

export const TimscdrActivitiesPage: React.FC = () => {
  const [kind, setKind] = useState('all');
  const [q, setQ] = useState('');
  const [academicYear, setAcademicYear] = useState('');
  const [page, setPage] = useState(1);

  const activitiesQ = useQuery({
    queryKey: ['timscdr-activities', kind, q, academicYear, page],
    queryFn: () => {
      const sp = new URLSearchParams({
        kind,
        page: String(page),
        page_size: '15',
      });
      if (q.trim()) sp.set('q', q.trim());
      if (academicYear) sp.set('academic_year', academicYear);
      return apiFetch<{
        total: number;
        page: number;
        page_size: number;
        academic_years: string[];
        items: ActivityTrainingItem[];
      }>(`/timscdr/activities?${sp.toString()}`);
    },
  });

  const totalPages = Math.max(1, Math.ceil((activitiesQ.data?.total || 0) / 15));

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <Badge variant="highlight">Pre-Placement & Mentorship</Badge>
          <Badge variant="success">Verified Institutional Logs</Badge>
        </div>
        <h1 className="font-display font-extrabold text-3xl text-ink">
          Alumni Interactions, Mock Interviews & Training
        </h1>
        <p className="text-sm text-muted max-w-2xl mt-1">
          Official TIMSCDR guest lectures, alumni mentoring interactions, pre-placement aptitude & career sessions, virtual mock interview panelists, industrial visits, and hackathons.
        </p>
      </div>

      <Tabs
        activeId={kind}
        onChange={(v) => {
          setKind(v);
          setPage(1);
        }}
        items={[
          { id: 'all', label: 'All Sessions' },
          { id: 'activities', label: 'Alumni Interactions & Visits' },
          { id: 'training', label: 'Pre-Placement Training' },
          { id: 'mock_interviews', label: 'Mock Interviews' },
          { id: 'guest_lectures', label: 'Guest Lectures' },
        ]}
      />

      <Card className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="md:col-span-2">
          <SearchBar
            value={q}
            onChange={(v) => {
              setQ(v);
              setPage(1);
            }}
            placeholder="Search topic, speaker, company, or program..."
          />
        </div>
        <Select
          value={academicYear}
          onChange={(e) => {
            setAcademicYear(e.target.value);
            setPage(1);
          }}
          options={[
            { value: '', label: 'All Academic Years' },
            ...(activitiesQ.data?.academic_years || []).map((ay) => ({
              value: ay,
              label: `AY ${ay}`,
            })),
          ]}
        />
      </Card>

      {activitiesQ.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => <Skeleton key={i} className="h-44" />)}
        </div>
      ) : (activitiesQ.data?.items || []).length === 0 ? (
        <EmptyState
          title="No sessions match these filters"
          description="Try selecting a different academic year or clearing your search."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {(activitiesQ.data?.items || []).map((item) => (
              <Card key={item.id} className="flex flex-col justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <Badge
                      variant={
                        item.category === 'Mock Interview'
                          ? 'highlight'
                          : item.record_kind === 'activity'
                          ? 'accent'
                          : 'neutral'
                      }
                    >
                      {item.category === 'Mock Interview' ? (
                        <Sparkles className="w-3 h-3" />
                      ) : item.record_kind === 'activity' ? (
                        <Users className="w-3 h-3" />
                      ) : (
                        <Mic2 className="w-3 h-3" />
                      )}
                      {item.category}
                    </Badge>
                    <span className="text-[11px] font-bold text-muted whitespace-nowrap">
                      AY {item.academic_year}
                    </span>
                  </div>

                  <h3 className="font-display font-extrabold text-base leading-snug">
                    {item.title}
                  </h3>

                  <div className="text-xs space-y-0.5">
                    <div className="font-bold text-ink">Speaker: {item.speaker_name}</div>
                    <div className="text-muted">Org / Role: {item.organization}</div>
                    <div className="inline-flex items-center gap-1 text-muted pt-0.5">
                      <Calendar className="w-3 h-3" />
                      <span>{item.event_date}</span>
                    </div>
                  </div>

                  {item.description && (
                    <p className="text-xs text-muted line-clamp-3">{item.description}</p>
                  )}
                </div>

                <SourceAttribution
                  sourceUrl={item.source_url}
                  sourceTitle={item.source_title}
                  verificationStatus={item.verification_status}
                  compact
                />
              </Card>
            ))}
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="text-xs font-semibold text-muted">
              Page {page} of {totalPages} ({activitiesQ.data?.total ?? 0} verified sessions & events)
            </span>
            <div className="flex gap-2">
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
  );
};
