import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  ExternalLink,
  PlusCircle,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiFetch, ApiError } from '../../lib/api';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatCard,
  Tabs,
} from '../../components/ui';

interface DataSourceItem {
  id: number;
  name: string;
  url: string;
  source_type: string;
  access_status: string;
  robots_policy: string;
  terms_note: string;
  sync_enabled: boolean;
  last_synced_at: string | null;
  last_status: string;
  last_error: string;
  record_count: number;
}

interface SyncHistoryItem {
  id: number;
  started_at: string | null;
  completed_at: string | null;
  mode: string;
  status: string;
  sources_checked: number;
  inserted_count: number;
  updated_count: number;
  unchanged_count: number;
  skipped_count: number;
  pending_review_count: number;
  errors: { source: string; error: string }[];
  summary: string;
}

interface PendingReviewItem {
  target_type: string;
  id: number;
  title: string;
  subtitle: string;
  academic_year: string;
  source_url: string;
  source_title: string;
  verification_status: string;
  collected_at: string | null;
}

export const TimscdrSyncPage: React.FC = () => {
  const qc = useQueryClient();
  const [tab, setTab] = useState('sources');
  const [requireApproval, setRequireApproval] = useState(true);
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [importOpen, setImportOpen] = useState(false);

  const [targetType, setTargetType] = useState('alumni_profiles');
  const [importAutoApprove, setImportAutoApprove] = useState(false);
  const [formFields, setFormFields] = useState({
    nameOrTitle: '',
    orgOrCompany: '',
    designationOrType: '',
    batchOrYear: '',
    dateStr: '',
    description: '',
    source_url: 'https://alumni.timscdrmumbai.in/',
    source_title: 'TIMSCDR Authorized Institutional Entry',
  });

  const sourcesQ = useQuery({
    queryKey: ['timscdr-sources'],
    queryFn: () =>
      apiFetch<{
        pending_review_count: number;
        sources: DataSourceItem[];
        sync_history: SyncHistoryItem[];
      }>('/timscdr/sources'),
  });

  const pendingQ = useQuery({
    queryKey: ['timscdr-pending'],
    queryFn: () => apiFetch<{ total: number; items: PendingReviewItem[] }>('/timscdr/pending'),
  });

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ['timscdr-sources'] });
    qc.invalidateQueries({ queryKey: ['timscdr-pending'] });
    qc.invalidateQueries({ queryKey: ['timscdr-overview'] });
    qc.invalidateQueries({ queryKey: ['timscdr-alumni'] });
    qc.invalidateQueries({ queryKey: ['timscdr-stories'] });
    qc.invalidateQueries({ queryKey: ['timscdr-activities'] });
  };

  const syncMut = useMutation({
    mutationFn: () =>
      apiFetch<{
        status: string;
        summary: string;
        errors: { source: string; error: string }[];
      }>('/timscdr/sync', {
        method: 'POST',
        body: JSON.stringify({ auto_approve: !requireApproval }),
      }),
    onSuccess: (res) => {
      invalidateAll();
      setFeedback({
        tone: res.errors.length > 0 ? 'error' : 'success',
        text: res.errors.length > 0 ? `${res.summary} (${res.errors.length} warning/error logged)` : res.summary,
      });
    },
    onError: (err) => {
      setFeedback({
        tone: 'error',
        text: err instanceof ApiError ? err.message : 'Sync failed unexpectedly',
      });
    },
  });

  const reviewMut = useMutation({
    mutationFn: (vars: { target_type: string; item_id: number; action: 'approve' | 'reject' }) =>
      apiFetch<{ message: string }>('/timscdr/review', {
        method: 'POST',
        body: JSON.stringify(vars),
      }),
    onSuccess: (res) => {
      invalidateAll();
      setFeedback({ tone: 'success', text: res.message });
    },
    onError: (err) => {
      setFeedback({
        tone: 'error',
        text: err instanceof ApiError ? err.message : 'Review action failed',
      });
    },
  });

  const importMut = useMutation({
    mutationFn: () => {
      const base = {
        source_url: formFields.source_url,
        source_title: formFields.source_title,
        academic_year: formFields.batchOrYear,
      };
      let payload: Record<string, unknown> = base;
      if (targetType === 'alumni_profiles') {
        payload = {
          ...base,
          full_name: formFields.nameOrTitle,
          current_company: formFields.orgOrCompany || 'Not Publicly Available',
          current_designation: formFields.designationOrType || 'Not Publicly Available',
          batch_label: formFields.batchOrYear || 'Not Publicly Available',
          passing_year: /^\d{4}$/.test(formFields.batchOrYear.trim())
            ? Number(formFields.batchOrYear.trim())
            : null,
          bio: formFields.description,
        };
      } else if (targetType === 'training_sessions') {
        payload = {
          ...base,
          title: formFields.nameOrTitle,
          speaker_name: formFields.designationOrType || 'Not Publicly Available',
          organization: formFields.orgOrCompany || 'Not Publicly Available',
          session_date: formFields.dateStr,
          description: formFields.description,
        };
      } else if (targetType === 'alumni_activities') {
        payload = {
          ...base,
          title: formFields.nameOrTitle,
          activity_type: formFields.designationOrType || 'Alumni Interaction',
          speaker_company: formFields.orgOrCompany || 'Not Publicly Available',
          event_date: formFields.dateStr,
          description: formFields.description,
        };
      } else if (targetType === 'alumni_testimonials') {
        payload = {
          ...base,
          alumni_name: formFields.nameOrTitle,
          role_company: formFields.orgOrCompany || 'Not Publicly Available',
          batch_label: formFields.batchOrYear || 'Not Publicly Available',
          testimonial_text: formFields.description,
        };
      }

      return apiFetch<{ message: string }>('/timscdr/manual-import', {
        method: 'POST',
        body: JSON.stringify({
          target_type: targetType,
          auto_approve: importAutoApprove,
          payload,
        }),
      });
    },
    onSuccess: (res) => {
      invalidateAll();
      setImportOpen(false);
      setFeedback({ tone: 'success', text: res.message });
      setFormFields({
        nameOrTitle: '',
        orgOrCompany: '',
        designationOrType: '',
        batchOrYear: '',
        dateStr: '',
        description: '',
        source_url: 'https://alumni.timscdrmumbai.in/',
        source_title: 'TIMSCDR Authorized Institutional Entry',
      });
    },
    onError: (err) => {
      setFeedback({
        tone: 'error',
        text: err instanceof ApiError ? err.message : 'Manual import failed',
      });
    },
  });

  const pendingCount = sourcesQ.data?.pending_review_count ?? pendingQ.data?.total ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="highlight">Admin & TPO Governance</Badge>
            <Badge variant="success">robots.txt Compliant</Badge>
          </div>
          <h1 className="font-display font-extrabold text-3xl text-ink">
            TIMSCDR Data Sync & Review Center
          </h1>
          <p className="text-sm text-muted max-w-2xl mt-1">
            Manage official TIMSCDR data sources, run controlled synchronization, inspect sync errors, approve queued updates before publishing, and manually import authorized records from restricted portals.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            icon={<PlusCircle className="w-4 h-4" />}
            onClick={() => setImportOpen(true)}
          >
            Manual Import
          </Button>
          <Button
            variant="highlight"
            loading={syncMut.isPending}
            icon={<RefreshCw className="w-4 h-4" />}
            onClick={() => syncMut.mutate()}
          >
            Run Official Sync
          </Button>
        </div>
      </div>

      {/* Sync Governance Toggle & Feedback */}
      <Card warm className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2.5 text-sm font-bold text-ink cursor-pointer">
          <input
            type="checkbox"
            checked={requireApproval}
            onChange={(e) => setRequireApproval(e.target.checked)}
            className="w-4 h-4 accent-[#2563EB]"
          />
          Require Admin/TPO approval before publishing newly detected records
        </label>
        <span className="text-xs text-muted">
          Restricted endpoints (/profile/* on alumni.timscdrmumbai.in &amp; /api/admin/*) are strictly blocked per robots.txt &amp; policy.
        </span>
      </Card>

      {feedback && (
        <Card
          className={`flex items-center gap-3 ${
            feedback.tone === 'success' ? 'bg-[#DCFCE7] text-[#14532D]' : 'bg-[#FEE2E2] text-[#7F1D1D]'
          }`}
        >
          {feedback.tone === 'success' ? (
            <CheckCircle2 className="w-5 h-5 shrink-0" />
          ) : (
            <AlertTriangle className="w-5 h-5 shrink-0" />
          )}
          <span className="text-sm font-bold">{feedback.text}</span>
        </Card>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          label="Tracked Official Sources"
          value={sourcesQ.data?.sources.length ?? 0}
          delta="PDFs, APIs & Webpages"
          icon={<Database className="w-4 h-4" />}
        />
        <StatCard
          label="Pending Review Queue"
          value={pendingCount}
          delta={pendingCount > 0 ? 'Awaiting approval' : 'Queue clear'}
          deltaTone={pendingCount > 0 ? 'neutral' : 'positive'}
          icon={<ShieldAlert className="w-4 h-4" />}
          highlight={pendingCount > 0}
        />
        <StatCard
          label="Sync Runs Logged"
          value={sourcesQ.data?.sync_history.length ?? 0}
          delta="Audit history"
          icon={<ShieldCheck className="w-4 h-4" />}
        />
      </div>

      <Tabs
        activeId={tab}
        onChange={setTab}
        items={[
          { id: 'sources', label: 'Source Registry', badge: sourcesQ.data?.sources.length ?? 0 },
          { id: 'pending', label: 'Approval Queue', badge: pendingCount },
          { id: 'history', label: 'Sync History', badge: sourcesQ.data?.sync_history.length ?? 0 },
        ]}
      />

      {/* TAB 1: SOURCE REGISTRY */}
      {tab === 'sources' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sourcesQ.isLoading ? (
            [1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-44" />)
          ) : (
            (sourcesQ.data?.sources || []).map((s) => (
              <Card key={s.id} className="flex flex-col justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-display font-extrabold text-base">{s.name}</h3>
                    <Badge
                      variant={
                        s.last_status === 'synced'
                          ? 'success'
                          : s.last_status === 'error'
                          ? 'danger'
                          : 'warning'
                      }
                    >
                      {s.last_status}
                    </Badge>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="neutral">{s.source_type}</Badge>
                    <Badge variant="accent">{s.access_status}</Badge>
                    <Badge variant="neutral">{s.record_count} records</Badge>
                  </div>
                  <p className="text-xs text-muted">{s.terms_note}</p>
                  <p className="text-[11px] font-semibold text-ink">Robots: {s.robots_policy}</p>
                  {s.last_error && (
                    <div className="text-xs font-bold text-[#7F1D1D] bg-[#FEE2E2] p-2 rounded-[10px]">
                      Last Error: {s.last_error}
                    </div>
                  )}
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-ink/15 text-xs">
                  <span className="text-muted">
                    {s.last_synced_at
                      ? `Synced: ${new Date(s.last_synced_at).toLocaleString()}`
                      : 'Auto-sync disabled'}
                  </span>
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-bold text-accent hover:underline"
                  >
                    Open Source <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {/* TAB 2: PENDING APPROVAL QUEUE */}
      {tab === 'pending' && (
        <div className="space-y-3">
          {pendingQ.isLoading ? (
            <Skeleton className="h-48" />
          ) : (pendingQ.data?.items || []).length === 0 ? (
            <EmptyState
              title="No records waiting for approval"
              description="New items discovered during live sync or submitted via Manual Import appear here before going live."
            />
          ) : (
            (pendingQ.data?.items || []).map((item) => (
              <Card key={`${item.target_type}-${item.id}`} className="flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge variant="warning">pending_review</Badge>
                    <Badge variant="neutral">{item.target_type}</Badge>
                    {item.academic_year && <Badge variant="neutral">{item.academic_year}</Badge>}
                  </div>
                  <h3 className="font-display font-extrabold text-base">{item.title}</h3>
                  {item.subtitle && <p className="text-xs font-semibold text-muted">{item.subtitle}</p>}
                  <a
                    href={item.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-bold text-accent hover:underline"
                  >
                    {item.source_title} <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    loading={reviewMut.isPending}
                    icon={<CheckCircle2 className="w-4 h-4" />}
                    onClick={() =>
                      reviewMut.mutate({ target_type: item.target_type, item_id: item.id, action: 'approve' })
                    }
                  >
                    Approve &amp; Publish
                  </Button>
                  <Button
                    variant="danger"
                    size="sm"
                    loading={reviewMut.isPending}
                    icon={<XCircle className="w-4 h-4" />}
                    onClick={() =>
                      reviewMut.mutate({ target_type: item.target_type, item_id: item.id, action: 'reject' })
                    }
                  >
                    Reject
                  </Button>
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {/* TAB 3: SYNC HISTORY */}
      {tab === 'history' && (
        <Card>
          {(sourcesQ.data?.sync_history || []).length === 0 ? (
            <EmptyState
              title="No manual sync runs yet"
              description="Click 'Run Official Sync' above to check TIMSCDR endpoints for newly published updates."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse">
                <thead>
                  <tr className="border-b-2 border-ink bg-surface-warm text-left font-display text-xs uppercase">
                    <th className="py-2.5 px-3">Started</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Checked</th>
                    <th className="py-2.5 px-3">New</th>
                    <th className="py-2.5 px-3">Unchanged</th>
                    <th className="py-2.5 px-3">Summary &amp; Errors</th>
                  </tr>
                </thead>
                <tbody>
                  {(sourcesQ.data?.sync_history || []).map((h) => (
                    <tr key={h.id} className="border-b border-ink/15">
                      <td className="py-2.5 px-3 text-xs whitespace-nowrap">
                        {h.started_at ? new Date(h.started_at).toLocaleString() : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge
                          variant={
                            h.status === 'completed'
                              ? 'success'
                              : h.status === 'partial_with_errors'
                              ? 'danger'
                              : 'warning'
                          }
                        >
                          {h.status}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3">{h.sources_checked}</td>
                      <td className="py-2.5 px-3 font-bold text-accent">{h.inserted_count}</td>
                      <td className="py-2.5 px-3">{h.unchanged_count}</td>
                      <td className="py-2.5 px-3 text-xs">
                        <div>{h.summary}</div>
                        {h.errors.length > 0 && (
                          <div className="text-[#7F1D1D] font-semibold mt-1">
                            Errors: {h.errors.map((e) => `${e.source}: ${e.error}`).join('; ')}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* MANUAL AUTHORIZED IMPORT MODAL */}
      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Manual Authorized TIMSCDR Import"
        size="md"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setImportOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              loading={importMut.isPending}
              onClick={() => importMut.mutate()}
            >
              Submit Import
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <p className="text-xs text-muted">
            Use this workflow to add officially verified records from login-gated alumni portal bulletins or newly issued circulars while preserving mandatory source attribution.
          </p>
          <Select
            label="Record Category"
            value={targetType}
            onChange={(e) => setTargetType(e.target.value)}
            options={[
              { value: 'alumni_profiles', label: 'Alumni Profile' },
              { value: 'training_sessions', label: 'Training Session / Guest Lecture' },
              { value: 'alumni_activities', label: 'Alumni / Industry Activity' },
              { value: 'alumni_testimonials', label: 'Alumni Testimonial' },
            ]}
          />
          <Input
            label={targetType === 'alumni_profiles' || targetType === 'alumni_testimonials' ? 'Full Name *' : 'Title *'}
            value={formFields.nameOrTitle}
            onChange={(e) => setFormFields({ ...formFields, nameOrTitle: e.target.value })}
            placeholder="Exact official name or session title"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Company / Organization"
              value={formFields.orgOrCompany}
              onChange={(e) => setFormFields({ ...formFields, orgOrCompany: e.target.value })}
              placeholder="Not Publicly Available if omitted"
            />
            <Input
              label={targetType === 'alumni_profiles' ? 'Designation' : 'Speaker / Activity Type'}
              value={formFields.designationOrType}
              onChange={(e) => setFormFields({ ...formFields, designationOrType: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Batch / Academic Year"
              value={formFields.batchOrYear}
              onChange={(e) => setFormFields({ ...formFields, batchOrYear: e.target.value })}
              placeholder="e.g. 2024 or 2024-2025"
            />
            <Input
              label="Date (optional)"
              value={formFields.dateStr}
              onChange={(e) => setFormFields({ ...formFields, dateStr: e.target.value })}
              placeholder="e.g. 2025-10-15"
            />
          </div>
          <Input
            label="Official Source URL *"
            value={formFields.source_url}
            onChange={(e) => setFormFields({ ...formFields, source_url: e.target.value })}
          />
          <Input
            label="Official Source Title *"
            value={formFields.source_title}
            onChange={(e) => setFormFields({ ...formFields, source_title: e.target.value })}
          />
          <div className="flex flex-col gap-1.5">
            <label className="font-display font-bold text-sm text-ink">
              {targetType === 'alumni_testimonials' ? 'Testimonial Quote *' : 'Summary / Notes'}
            </label>
            <textarea
              rows={3}
              value={formFields.description}
              onChange={(e) => setFormFields({ ...formFields, description: e.target.value })}
              className="w-full rounded-[14px] bg-surface px-3.5 py-2 text-sm text-ink nb-border nb-shadow-sm"
            />
          </div>
          <label className="flex items-center gap-2 text-xs font-bold text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={importAutoApprove}
              onChange={(e) => setImportAutoApprove(e.target.checked)}
              className="w-4 h-4 accent-[#2563EB]"
            />
            Publish immediately as verified (otherwise queued as pending_review)
          </label>
        </div>
      </Modal>
    </div>
  );
};
