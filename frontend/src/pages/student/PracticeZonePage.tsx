import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Award, CheckCircle2, Clock, Play, Trophy, XCircle } from 'lucide-react';
import { Badge, Button, Card, Chip, Skeleton, Table, Column } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface QuizSummary {
  id: number;
  category: string;
  title: string;
  question_count: number;
}

interface QuizStats {
  recent_attempts: Array<{
    id: number;
    quiz_id: number;
    quiz_title: string;
    category: string;
    score: number;
    time_taken: number;
    created_at: string;
  }>;
  category_accuracy: Array<{ category: string; avg_score: number; attempts: number }>;
  leaderboard: Array<{
    rank: number;
    student_id: number;
    name: string;
    roll_no: string;
    branch: string;
    avg_score: number;
    attempts: number;
  }>;
}

interface ActiveQuiz {
  id: number;
  category: string;
  title: string;
  questions: Array<{ id: number; text: string; options: string[]; difficulty: string }>;
}

interface QuizResult {
  attempt_id: number;
  score: number;
  correct_count: number;
  total_questions: number;
  review: Array<{
    question_id: number;
    text: string;
    chosen_index: number;
    correct_index: number;
    is_correct: boolean;
    explanation: string;
    options: string[];
  }>;
}

export const PracticeZonePage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [catFilter, setCatFilter] = useState<string>('');
  const [activeQuiz, setActiveQuiz] = useState<ActiveQuiz | null>(null);
  const [answers, setAnswers] = useState<number[]>([]);
  const [secondsLeft, setSecondsLeft] = useState(300);
  const [result, setResult] = useState<QuizResult | null>(null);

  const { data: quizzes = [], isLoading } = useQuery<QuizSummary[]>({
    queryKey: ['quizzes', catFilter],
    queryFn: () => apiFetch<QuizSummary[]>(catFilter ? `/quizzes?category=${encodeURIComponent(catFilter)}` : '/quizzes'),
  });

  const { data: stats } = useQuery<QuizStats>({
    queryKey: ['quiz-stats'],
    queryFn: () => apiFetch<QuizStats>('/quizzes/stats/me'),
  });

  const startQuiz = async (quizId: number) => {
    try {
      const qz = await apiFetch<ActiveQuiz>(`/quizzes/${quizId}`);
      setActiveQuiz(qz);
      setAnswers(new Array(qz.questions.length).fill(-1));
      setSecondsLeft(qz.questions.length * 45);
      setResult(null);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to start quiz', 'error');
    }
  };

  const submitMut = useMutation({
    mutationFn: () =>
      apiFetch<QuizResult>(`/quizzes/${activeQuiz!.id}/submit`, {
        method: 'POST',
        body: JSON.stringify({
          answers,
          time_taken: Math.max(10, activeQuiz!.questions.length * 45 - secondsLeft),
        }),
      }),
    onSuccess: (res) => {
      setResult(res);
      qc.invalidateQueries({ queryKey: ['quiz-stats'] });
      showToast(`Quiz scored: ${res.score}% (${res.correct_count}/${res.total_questions})`, 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  useEffect(() => {
    if (!activeQuiz || result) return;
    const timer = setInterval(() => {
      setSecondsLeft((s) => {
        if (s <= 1) {
          clearInterval(timer);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [activeQuiz, result]);

  const lbColumns: Column<QuizStats['leaderboard'][0]>[] = [
    { key: 'rank', header: '#', render: (r) => <Badge variant={r.rank <= 3 ? 'highlight' : 'neutral'}>#{r.rank}</Badge> },
    {
      key: 'name',
      header: 'Student',
      render: (r) => (
        <div>
          <div className="font-display font-bold">{r.name}</div>
          <div className="text-xs text-muted">{r.roll_no} · {r.branch}</div>
        </div>
      ),
    },
    { key: 'attempts', header: 'Quizzes', render: (r) => <span>{r.attempts}</span> },
    { key: 'score', header: 'Avg Score', render: (r) => <span className="font-display font-extrabold">{r.avg_score}%</span> },
  ];

  if (isLoading) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Practice Zone & Batch Leaderboard</h1>
          <p className="text-sm text-muted mt-1">
            Timed Aptitude, Logical, Verbal, DSA, and CS Core sprints with instant explanations.
          </p>
        </div>
        <Badge variant="highlight">250+ Questions</Badge>
      </div>

      {activeQuiz ? (
        <Card className="flex flex-col gap-5">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b-2 border-ink">
            <div>
              <Badge variant="accent">{activeQuiz.category}</Badge>
              <h2 className="text-xl font-display font-extrabold mt-1">{activeQuiz.title}</h2>
            </div>
            <div className="flex items-center gap-3">
              {!result && (
                <Badge variant="highlight">
                  <Clock className="w-3.5 h-3.5" /> {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, '0')}
                </Badge>
              )}
              <Button variant="secondary" size="sm" onClick={() => setActiveQuiz(null)}>
                Exit Quiz
              </Button>
            </div>
          </div>

          {!result ? (
            <>
              <div className="flex flex-col gap-5">
                {activeQuiz.questions.map((q, qIdx) => (
                  <div key={q.id} className="p-4 rounded-card bg-surface-warm nb-border">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="font-display font-extrabold text-sm">
                        Q{qIdx + 1}. {q.text}
                      </span>
                      <Badge variant="neutral">{q.difficulty}</Badge>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 mt-3">
                      {q.options.map((opt, oIdx) => {
                        const picked = answers[qIdx] === oIdx;
                        return (
                          <button
                            key={oIdx}
                            type="button"
                            onClick={() => {
                              const next = [...answers];
                              next[qIdx] = oIdx;
                              setAnswers(next);
                            }}
                            className={`text-left p-3 rounded-[12px] nb-border text-sm font-semibold min-h-[44px] ${
                              picked ? 'bg-highlight text-[#111111] nb-shadow-sm' : 'bg-surface hover:bg-surface/80'
                            }`}
                          >
                            {opt}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
              <div className="flex justify-end">
                <Button variant="primary" size="lg" loading={submitMut.isPending} onClick={() => submitMut.mutate()}>
                  Submit & Grade Quiz
                </Button>
              </div>
            </>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="p-5 rounded-card bg-highlight text-[#111111] nb-border flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-display font-bold uppercase">Final Quiz Score</div>
                  <div className="text-3xl font-display font-extrabold">
                    {result.score}% ({result.correct_count}/{result.total_questions} correct)
                  </div>
                </div>
                <Button variant="secondary" onClick={() => setActiveQuiz(null)}>
                  Back to Quizzes & Leaderboard
                </Button>
              </div>

              {result.review.map((rev, idx) => (
                <div key={rev.question_id} className="p-4 rounded-card bg-surface-warm nb-border">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-display font-bold text-sm">
                      Q{idx + 1}. {rev.text}
                    </span>
                    {rev.is_correct ? (
                      <Badge variant="success"><CheckCircle2 className="w-3.5 h-3.5" /> Correct</Badge>
                    ) : (
                      <Badge variant="danger"><XCircle className="w-3.5 h-3.5" /> Incorrect</Badge>
                    )}
                  </div>
                  <p className="text-xs mt-2">
                    <strong>Correct Answer:</strong> {rev.options[rev.correct_index]}
                  </p>
                  <p className="text-xs text-muted mt-1">
                    <strong>Explanation:</strong> {rev.explanation}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {['', 'Aptitude', 'Logical', 'Verbal', 'DSA', 'CS Core'].map((cat) => (
              <Chip key={cat || 'all'} active={catFilter === cat} onClick={() => setCatFilter(cat)}>
                {cat || 'All Categories'}
              </Chip>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {quizzes.map((qz) => (
              <Card key={qz.id} className="flex flex-col justify-between gap-4">
                <div>
                  <Badge variant="highlight">{qz.category}</Badge>
                  <h2 className="text-lg font-display font-extrabold mt-2">{qz.title}</h2>
                  <p className="text-xs text-muted mt-1">{qz.question_count} questions · 10-question timed sprint</p>
                </div>
                <Button variant="primary" size="sm" onClick={() => startQuiz(qz.id)} icon={<Play className="w-4 h-4" />}>
                  Start Timed Quiz
                </Button>
              </Card>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <Card className="lg:col-span-5">
              <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
                <Award className="w-5 h-5 text-accent" /> Your Category Accuracy
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats?.category_accuracy || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                    <XAxis dataKey="category" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Bar dataKey="avg_score" name="Avg %" fill="#C8173F" stroke="#111111" strokeWidth={2} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <div className="lg:col-span-7 flex flex-col gap-3">
              <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
                <Trophy className="w-5 h-5 text-accent" /> Batch Leaderboard
              </h2>
              <Table
                data={stats?.leaderboard || []}
                columns={lbColumns}
                keyExtractor={(r) => r.student_id}
                pageSize={8}
              />
            </div>
          </div>
        </>
      )}
    </div>
  );
};
