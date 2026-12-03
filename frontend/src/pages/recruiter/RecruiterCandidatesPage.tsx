import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarClock, Sparkles } from 'lucide-react';
import {
  Badge,
  Button,
  Column,
  Input,
  Modal,
  Select,
  Skeleton,
  Table,
  Textarea,
} from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface RecruiterJob {
  id: number;
  title: string;
}

interface CandidateRow {
  student_id: number;
  name: string;
  email: string;
  roll_no: string;
  branch: string;
  cgpa: number;
  backlogs: number;
  skills: string[];
  match_score: number;
  eligible: boolean;
  applied: boolean;
  application_id?: number | null;
  status: string;
  remarks: string;
  interview_date?: string | null;
}

export const RecruiterCandidatesPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [branch, setBranch] = useState('');
  const [minCgpa, setMinCgpa] = useState('0');
  const [skillFilter, setSkillFilter] = useState('');

  const [reviewCandidate, setReviewCandidate] = useState<CandidateRow | null>(null);
  const [nextStatus, setNextStatus] = useState('shortlisted');
  const [remarks, setRemarks] = useState('');
  const [interviewDate, setInterviewDate] = useState('');

  const { data: jobs = [] } = useQuery<RecruiterJob[]>({
    queryKey: ['recruiter-jobs'],
    queryFn: () => apiFetch<RecruiterJob[]>('/recruiter/jobs'),
  });

  const { data, isLoading } = useQuery<{ job: RecruiterJob; candidates: CandidateRow[] }>({
    queryKey: ['recruiter-candidates', selectedJobId, branch, minCgpa, skillFilter],
    queryFn: () =>
      apiFetch(
        `/recruiter/candidates?${selectedJobId ? `job_id=${selectedJobId}&` : ''}branch=${branch}&min_cgpa=${minCgpa || 0}&skill=${encodeURIComponent(skillFilter)}`
      ),
  });

  const updateMut = useMutation({
    mutationFn: () =>
      apiFetch(`/recruiter/applications/${reviewCandidate!.application_id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: nextStatus,
          remarks,
          interview_date: interviewDate ? `${interviewDate}:00Z` : null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['recruiter-candidates'] });
      setReviewCandidate(null);
      showToast('Candidate status updated and student notified!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const columns: Column<CandidateRow>[] = [
    {
      key: 'name',
      header: 'Candidate',
      sortable: true,
      sortValue: (r) => r.name,
      render: (r) => (
        <div>
          <div className="font-display font-bold">{r.name}</div>
          <div className="text-xs text-muted">
            {r.roll_no} · {r.branch}
          </div>
        </div>
      ),
    },
    {
      key: 'cgpa',
      header: 'CGPA',
      sortable: true,
      sortValue: (r) => r.cgpa,
      render: (r) => <span className="font-bold">{r.cgpa.toFixed(2)}</span>,
    },
    {
      key: 'match',
      header: 'AI Match',
      sortable: true,
      sortValue: (r) => r.match_score,
      render: (r) => (
        <Badge variant={r.match_score >= 75 ? 'highlight' : 'neutral'}>
          <Sparkles className="w-3 h-3" /> {r.match_score}%
        </Badge>
      ),
    },
    {
      key: 'skills',
      header: 'Top Skills',
      render: (r) => (
        <div className="flex flex-wrap gap-1 max-w-xs">
          {r.skills.slice(0, 4).map((s) => (
            <Badge key={s} variant="neutral">
              {s}
            </Badge>
          ))}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Pipeline',
      render: (r) => (
        <Badge
          variant={
            r.status === 'selected'
              ? 'success'
              : r.status === 'shortlisted' || r.status === 'interview'
              ? 'highlight'
              : r.status === 'rejected'
              ? 'danger'
              : 'neutral'
          }
        >
          {r.status.replace(/_/g, ' ').toUpperCase()}
        </Badge>
      ),
    },
    {
      key: 'action',
      header: 'Action',
      render: (r) =>
        r.application_id ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setReviewCandidate(r);
              setNextStatus(r.status === 'applied' ? 'shortlisted' : r.status);
              setRemarks(r.remarks || '');
            }}
            icon={<CalendarClock className="w-3.5 h-3.5" />}
          >
            Shortlist / Update
          </Button>
        ) : (
          <span className="text-xs text-muted font-semibold">Eligible (Not Applied)</span>
        ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-display font-extrabold">AI-Ranked Candidates</h1>
        <p className="text-sm text-muted mt-1">
          Privacy-scoped to applicants & eligible candidates for your roles, ranked by AI match score.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <Select
          label="Job Role"
          value={selectedJobId || String(data?.job?.id || '')}
          onChange={(e) => setSelectedJobId(e.target.value)}
          options={jobs.map((j) => ({ value: String(j.id), label: j.title }))}
        />
        <Select
          label="Branch"
          value={branch}
          onChange={(e) => setBranch(e.target.value)}
          options={[
            { value: '', label: 'All Branches' },
            ...['CSE', 'IT', 'ECE', 'EEE', 'ME', 'CE'].map((b) => ({ value: b, label: b })),
          ]}
        />
        <Input
          label="Min CGPA"
          type="number"
          step="0.5"
          value={minCgpa}
          onChange={(e) => setMinCgpa(e.target.value)}
        />
        <Input
          label="Filter by Skill"
          value={skillFilter}
          onChange={(e) => setSkillFilter(e.target.value)}
          placeholder="e.g. Python, React..."
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <Table
          data={data?.candidates || []}
          columns={columns}
          keyExtractor={(r) => r.student_id}
          pageSize={12}
        />
      )}

      <Modal
        open={Boolean(reviewCandidate)}
        onClose={() => setReviewCandidate(null)}
        title={`Update Candidate: ${reviewCandidate?.name || ''}`}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updateMut.mutate();
          }}
          className="flex flex-col gap-4"
        >
          <Select
            label="Decision / Stage"
            value={nextStatus}
            onChange={(e) => setNextStatus(e.target.value)}
            options={[
              { value: 'shortlisted', label: 'Shortlisted' },
              { value: 'interview', label: 'Schedule Interview' },
              { value: 'selected', label: 'Selected (Offer)' },
              { value: 'rejected', label: 'Rejected' },
            ]}
          />
          <Input
            label="Interview Date & Time (Optional)"
            type="datetime-local"
            value={interviewDate}
            onChange={(e) => setInterviewDate(e.target.value)}
          />
          <Textarea
            label="Recruiter Remarks"
            value={remarks}
            onChange={(e) => setRemarks(e.target.value)}
            placeholder="Strong system design fundamentals..."
          />
          <Button type="submit" loading={updateMut.isPending}>
            Save & Notify Candidate
          </Button>
        </form>
      </Modal>
    </div>
  );
};
