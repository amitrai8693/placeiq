import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Bot, Mic, MicOff, Send, Sparkles } from 'lucide-react';
import { Badge, Button, Card, Input, Select, Textarea } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface TranscriptTurn {
  index: number;
  category: string;
  question: string;
  answer: string | null;
  evaluation: {
    score: number;
    strengths: string[];
    improvements: string[];
    sample_answer: string;
    engine: string;
  } | null;
}

interface InterviewSession {
  id: number;
  role: string;
  difficulty: string;
  transcript: TranscriptTurn[];
  score: number;
  feedback: {
    status: string;
    category_scores: Array<{ category: string; score: number }>;
    summary?: string;
  };
  created_at?: string;
}

export const MockInterviewPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const [role, setRole] = useState('Software Development Engineer');
  const [difficulty, setDifficulty] = useState('Medium');
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [answerText, setAnswerText] = useState('');
  const [listening, setListening] = useState(false);

  const { data: history = [] } = useQuery<InterviewSession[]>({
    queryKey: ['interview-history'],
    queryFn: () => apiFetch<InterviewSession[]>('/interviews/history'),
  });

  const startMut = useMutation({
    mutationFn: () =>
      apiFetch<InterviewSession>('/interviews/start', {
        method: 'POST',
        body: JSON.stringify({ role, difficulty }),
      }),
    onSuccess: (data) => {
      setSession(data);
      setAnswerText('');
      showToast('Mock interview started! Answer Question 1 below.', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const currentIdx = session
    ? session.transcript.findIndex((t) => t.answer === null)
    : -1;

  const answerMut = useMutation({
    mutationFn: () =>
      apiFetch<InterviewSession>(`/interviews/${session!.id}/answer`, {
        method: 'POST',
        body: JSON.stringify({ question_index: currentIdx, answer: answerText }),
      }),
    onSuccess: (updated) => {
      setSession(updated);
      setAnswerText('');
      qc.invalidateQueries({ queryKey: ['interview-history'] });
      if (updated.feedback.status === 'completed') {
        showToast(`Interview completed! Final Score: ${updated.score}/10`, 'success');
      }
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const toggleSpeech = () => {
    const SpeechRec = (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown })
      .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      showToast('Browser speech recognition is unavailable; please type your answer.', 'info');
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SpeechRec as any)();
    rec.lang = 'en-US';
    rec.interimResults = false;
    rec.onresult = (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => {
      const text = event.results[0][0].transcript;
      setAnswerText((prev) => (prev ? `${prev} ${text}` : text));
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">AI Mock Interview Studio</h1>
          <p className="text-sm text-muted mt-1">
            Role-specific Technical, Behavioral & HR rounds with instant scoring (1–10) and better sample answers.
          </p>
        </div>
        <Badge variant="highlight">Gemini / Mock AI Engine</Badge>
      </div>

      <Card warm className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-end">
        <div className="sm:col-span-5">
          <Input label="Target Role" value={role} onChange={(e) => setRole(e.target.value)} />
        </div>
        <div className="sm:col-span-4">
          <Select
            label="Difficulty"
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            options={[
              { value: 'Easy', label: 'Easy (Foundations)' },
              { value: 'Medium', label: 'Medium (Campus Standard)' },
              { value: 'Hard', label: 'Hard (Product / SDE-1)' },
            ]}
          />
        </div>
        <div className="sm:col-span-3">
          <Button
            variant="primary"
            className="w-full"
            loading={startMut.isPending}
            onClick={() => startMut.mutate()}
            icon={<Bot className="w-4 h-4" />}
          >
            Start New Session
          </Button>
        </div>
      </Card>

      {session && (
        <div className="flex flex-col gap-5">
          {/* Active Question */}
          {currentIdx >= 0 ? (
            <Card className="flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <Badge variant="accent">
                  Question {currentIdx + 1} of {session.transcript.length} ·{' '}
                  {session.transcript[currentIdx].category}
                </Badge>
                <Badge variant="neutral">Current Avg: {session.score}/10</Badge>
              </div>
              <h2 className="text-xl font-display font-extrabold">
                {session.transcript[currentIdx].question}
              </h2>
              <Textarea
                label="Your Response"
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                placeholder="Explain your approach, trade-offs, complexity, or STAR story..."
                rows={4}
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={toggleSpeech}
                  icon={listening ? <MicOff className="w-4 h-4 text-accent" /> : <Mic className="w-4 h-4" />}
                >
                  {listening ? 'Listening...' : 'Voice Input (Optional)'}
                </Button>
                <Button
                  variant="primary"
                  disabled={answerText.trim().length < 5}
                  loading={answerMut.isPending}
                  onClick={() => answerMut.mutate()}
                  icon={<Send className="w-4 h-4" />}
                >
                  Submit & Evaluate Answer
                </Button>
              </div>
            </Card>
          ) : (
            <Card warm className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <Badge variant="success">Interview Complete</Badge>
                  <h2 className="text-2xl font-display font-extrabold mt-2">
                    Overall Score: {session.score} / 10
                  </h2>
                  <p className="text-sm text-muted">{session.feedback.summary}</p>
                </div>
              </div>
              {session.feedback.category_scores.length > 0 && (
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={session.feedback.category_scores}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                      <XAxis dataKey="category" />
                      <YAxis domain={[0, 10]} />
                      <Tooltip />
                      <Bar dataKey="score" name="Score / 10" fill="#C8173F" stroke="#111111" strokeWidth={2} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          )}

          {/* Evaluated Turns */}
          {session.transcript
            .filter((t) => t.evaluation)
            .map((t) => (
              <Card key={t.index} className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="highlight">
                    Q{t.index + 1} · {t.category}
                  </Badge>
                  <Badge variant={t.evaluation!.score >= 7 ? 'success' : 'warning'}>
                    Score: {t.evaluation!.score} / 10
                  </Badge>
                </div>
                <div className="font-display font-bold text-sm">{t.question}</div>
                <div className="text-xs bg-surface-warm p-3 rounded-[12px] nb-border">
                  <strong>Your Answer:</strong> {t.answer}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-[12px] bg-[#DCFCE7] text-[#14532D] nb-border">
                    <strong>Strengths:</strong> {t.evaluation!.strengths.join(' ')}
                  </div>
                  <div className="p-3 rounded-[12px] bg-[#FEF3C7] text-[#78350F] nb-border">
                    <strong>Improvements:</strong> {t.evaluation!.improvements.join(' ')}
                  </div>
                </div>
                <div className="text-xs p-3 rounded-[12px] bg-surface-warm nb-border">
                  <strong className="inline-flex items-center gap-1">
                    <Sparkles className="w-3.5 h-3.5 text-accent" /> Better Sample Answer:
                  </strong>{' '}
                  {t.evaluation!.sample_answer}
                  <div className="text-[11px] text-muted mt-1">Engine: {t.evaluation!.engine}</div>
                </div>
              </Card>
            ))}
        </div>
      )}

      {/* History */}
      {history.length > 0 && (
        <Card>
          <h2 className="text-lg font-display font-extrabold mb-3">Past Mock Interview Reports</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.map((h) => (
              <button
                key={h.id}
                type="button"
                onClick={() => setSession(h)}
                className="text-left p-3.5 rounded-card bg-surface-warm nb-interactive flex flex-col gap-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-sm truncate">{h.role}</span>
                  <Badge variant="highlight">{h.score}/10</Badge>
                </div>
                <span className="text-xs text-muted">
                  {h.difficulty} · {h.feedback?.status || 'saved'}
                </span>
              </button>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
