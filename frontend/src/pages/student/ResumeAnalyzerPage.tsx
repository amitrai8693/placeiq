import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  CheckCircle2,
  FileSearch,
  Sparkles,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Badge,
  Button,
  Card,
  Chip,
  EmptyState,
  FileUpload,
  ProgressRing,
  Select,
  Textarea,
} from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface AnalysisResult {
  id: number;
  filename: string;
  matched_job_title?: string | null;
  ats_score: number;
  word_count: number;
  breakdown: Record<string, { score: number; max: number }>;
  sections: Record<string, string[]>;
  extracted_skills: string[];
  action_verbs_found: string[];
  jd_match: {
    score: number;
    matched_keywords: string[];
    missing_keywords: string[];
    engine: string;
  };
  suggestions: Array<{ impact: string; area: string; text: string }>;
  created_at: string;
}

interface HistoryItem {
  id: number;
  filename: string;
  ats_score: number;
  jd_score: number;
  extracted_skills_count: number;
  matched_job_title?: string | null;
  created_at: string;
  details: AnalysisResult;
}

interface OpenJobOption {
  id: number;
  title: string;
  company: string;
  required_skills: string[];
  description: string;
}

const BREAKDOWN_LABELS: Record<string, string> = {
  keyword_match: 'Keyword Match',
  section_completeness: 'Section Completeness',
  formatting: 'Formatting & Links',
  action_verbs: 'Action Verbs',
  quantified_achievements: 'Quantified Impact',
  length: 'Optimal Length',
};

export const ResumeAnalyzerPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [jdText, setJdText] = useState<string>('');
  const [activeResult, setActiveResult] = useState<AnalysisResult | null>(null);

  const { data: openJobs = [] } = useQuery<OpenJobOption[]>({
    queryKey: ['analyzer-open-jobs'],
    queryFn: () => apiFetch<OpenJobOption[]>('/analyzer/open-jobs'),
  });

  const { data: history = [] } = useQuery<HistoryItem[]>({
    queryKey: ['analyzer-history'],
    queryFn: () => apiFetch<HistoryItem[]>('/analyzer/history'),
  });

  const analyzeMut = useMutation({
    mutationFn: async () => {
      if (!selectedFile) throw new Error('Please upload a PDF or DOCX resume first.');
      const formData = new FormData();
      formData.append('file', selectedFile);
      if (jdText.trim()) formData.append('jd_text', jdText.trim());
      if (selectedJobId) formData.append('job_id', selectedJobId);

      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/analyzer/analyze`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ message: 'Analysis failed' }));
        throw new Error(err.message || 'Analysis failed');
      }
      return res.json() as Promise<AnalysisResult>;
    },
    onSuccess: (data) => {
      setActiveResult(data);
      qc.invalidateQueries({ queryKey: ['analyzer-history'] });
      showToast(`ATS Analysis complete! Score: ${data.ats_score}/100`, 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const trendData = [...history]
    .reverse()
    .map((h, idx) => ({
      run: `#${idx + 1}`,
      ats: h.ats_score,
      jd: h.jd_score,
    }));

  const currentView = activeResult || (history.length > 0 ? history[0].details : null);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">AI Resume Analyzer & JD Matcher</h1>
          <p className="text-sm text-muted mt-1">
            Upload PDF or DOCX to extract skills, score ATS readiness, and match against job descriptions.
          </p>
        </div>
        <Badge variant="highlight">NLP · TF-IDF Semantic Match</Badge>
      </div>

      {/* Upload & JD Selector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5 flex flex-col gap-4">
          <h2 className="text-lg font-display font-extrabold">1. Upload Resume</h2>
          <FileUpload
            accept=".pdf,.docx"
            maxSizeMb={5}
            onFileSelect={(f) => setSelectedFile(f)}
          />
        </Card>

        <Card className="lg:col-span-7 flex flex-col gap-4">
          <h2 className="text-lg font-display font-extrabold">2. Target Job Description (Optional)</h2>
          <Select
            label="Pick an Open Campus Job"
            value={selectedJobId}
            onChange={(e) => {
              const val = e.target.value;
              setSelectedJobId(val);
              const found = openJobs.find((j) => String(j.id) === val);
              if (found) {
                setJdText(`${found.title} at ${found.company}\n${found.description}\nSkills: ${found.required_skills.join(', ')}`);
              }
            }}
            options={[
              { value: '', label: '-- Custom JD / No Job Selected --' },
              ...openJobs.map((j) => ({
                value: String(j.id),
                label: `${j.title} @ ${j.company}`,
              })),
            ]}
          />
          <Textarea
            label="Or Paste Custom Job Description"
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="Paste job responsibilities and required skills here to compute semantic JD match..."
            rows={4}
          />
          <div className="flex justify-end">
            <Button
              variant="primary"
              onClick={() => analyzeMut.mutate()}
              loading={analyzeMut.isPending}
              disabled={!selectedFile}
              icon={<FileSearch className="w-4 h-4" />}
            >
              Analyze Resume Now
            </Button>
          </div>
        </Card>
      </div>

      {/* Results */}
      {!currentView ? (
        <EmptyState
          title="No Resume Analyzed Yet"
          description="Upload a PDF or DOCX resume above (for example, export one from Resume Builder!) to view your 6-factor ATS breakdown and JD match."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <Card warm className="lg:col-span-4 flex flex-col items-center justify-center text-center gap-3">
              <ProgressRing
                value={currentView.ats_score}
                size={140}
                strokeWidth={12}
                label="ATS Score"
                color={
                  currentView.ats_score >= 75
                    ? 'var(--color-success)'
                    : currentView.ats_score >= 55
                    ? 'var(--color-warning)'
                    : 'var(--color-accent)'
                }
              />
              <div>
                <div className="font-display font-extrabold text-lg">
                  {currentView.filename || 'Latest Analysis'}
                </div>
                <div className="text-xs text-muted">
                  {currentView.word_count} words · {currentView.extracted_skills.length} skills extracted
                </div>
              </div>
              {currentView.jd_match && currentView.jd_match.score > 0 && (
                <Badge variant="highlight">
                  JD Match: {currentView.jd_match.score}% ({currentView.jd_match.engine})
                </Badge>
              )}
            </Card>

            <Card className="lg:col-span-8">
              <h2 className="text-lg font-display font-extrabold mb-4">6-Factor ATS Breakdown</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {Object.entries(currentView.breakdown).map(([key, val]) => {
                  const pct = Math.round((val.score / val.max) * 100);
                  return (
                    <div key={key} className="p-3.5 rounded-card bg-surface-warm nb-border">
                      <div className="flex items-center justify-between text-xs font-display font-bold mb-1.5">
                        <span>{BREAKDOWN_LABELS[key] || key}</span>
                        <span>
                          {val.score} / {val.max}
                        </span>
                      </div>
                      <div className="w-full h-3 rounded-pill bg-surface nb-border overflow-hidden">
                        <div
                          className="h-full bg-accent"
                          style={{ width: `${Math.min(100, pct)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h2 className="text-lg font-display font-extrabold mb-3">Extracted Skills & Keywords</h2>
              <div className="flex flex-wrap gap-2 mb-4">
                {currentView.extracted_skills.length > 0 ? (
                  currentView.extracted_skills.map((s) => (
                    <Chip key={s} active>
                      {s}
                    </Chip>
                  ))
                ) : (
                  <p className="text-sm text-muted">No catalog skills detected.</p>
                )}
              </div>

              {currentView.jd_match &&
                (currentView.jd_match.matched_keywords.length > 0 ||
                  currentView.jd_match.missing_keywords.length > 0) && (
                  <div className="pt-4 border-t-2 border-ink flex flex-col gap-3">
                    <div>
                      <div className="text-xs font-display font-bold uppercase text-success flex items-center gap-1.5 mb-2">
                        <CheckCircle2 className="w-4 h-4" /> Matched JD Keywords
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {currentView.jd_match.matched_keywords.map((kw) => (
                          <Badge key={kw} variant="success">
                            {kw}
                          </Badge>
                        ))}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-display font-bold uppercase text-danger flex items-center gap-1.5 mb-2">
                        <XCircle className="w-4 h-4" /> Missing JD Keywords
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {currentView.jd_match.missing_keywords.map((kw) => (
                          <Badge key={kw} variant="danger">
                            {kw}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
            </Card>

            <Card>
              <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-accent" /> Actionable Suggestions (Impact Ordered)
              </h2>
              <div className="flex flex-col gap-3">
                {currentView.suggestions.map((sug, idx) => (
                  <div key={idx} className="p-3.5 rounded-card bg-surface-warm nb-border">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-display font-bold text-sm">{sug.area}</span>
                      <Badge
                        variant={
                          sug.impact === 'High'
                            ? 'danger'
                            : sug.impact === 'Medium'
                            ? 'warning'
                            : 'neutral'
                        }
                      >
                        {sug.impact} Impact
                      </Badge>
                    </div>
                    <p className="text-xs text-muted">{sug.text}</p>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {trendData.length > 0 && (
            <Card>
              <h2 className="text-lg font-display font-extrabold mb-4 flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-accent" /> ATS Score Improvement Over Time
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                    <XAxis dataKey="run" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Line type="monotone" dataKey="ats" name="ATS Score" stroke="#C8173F" strokeWidth={3} />
                    <Line type="monotone" dataKey="jd" name="JD Match %" stroke="#111111" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
