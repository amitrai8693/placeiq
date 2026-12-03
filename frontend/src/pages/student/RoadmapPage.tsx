import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { CheckSquare, ExternalLink, Map, SkipForward, Sparkles, Square } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ProgressRing,
  Select,
  Skeleton,
} from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface RoadmapTask {
  id: string;
  title: string;
  type: string;
  status: 'pending' | 'completed' | 'skipped';
}

interface RoadmapWeek {
  week: number;
  focus_skill: string;
  priority: string;
  current_level: number;
  mini_project: string;
  resources: Array<{ title: string; url: string }>;
  tasks: RoadmapTask[];
  adapted_note?: string;
}

interface RoadmapData {
  id: number;
  target_role: string;
  plan: RoadmapWeek[];
  progress: {
    total_tasks: number;
    completed: number;
    skipped: number;
    completion_pct: number;
  };
}

interface RoleOption {
  id: number;
  name: string;
}

export const RoadmapPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [params] = useSearchParams();
  const [selectedRoleId, setSelectedRoleId] = useState<string>(params.get('roleId') || '');

  const { data: roles = [] } = useQuery<RoleOption[]>({
    queryKey: ['roles-catalog'],
    queryFn: () => apiFetch<RoleOption[]>('/roles'),
  });

  const { data: roadmap, isLoading } = useQuery<RoadmapData | null>({
    queryKey: ['student-roadmap'],
    queryFn: () => apiFetch<RoadmapData | null>('/roadmaps/me'),
  });

  const generateMut = useMutation({
    mutationFn: () =>
      apiFetch<RoadmapData>('/roadmaps/generate', {
        method: 'POST',
        body: JSON.stringify(selectedRoleId ? { role_id: Number(selectedRoleId) } : {}),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student-roadmap'] });
      showToast('Personalized week-by-week roadmap generated!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const toggleTaskMut = useMutation({
    mutationFn: ({ taskId, status }: { taskId: string; status: string }) =>
      apiFetch<RoadmapData>(`/roadmaps/${roadmap!.id}/tasks`, {
        method: 'PATCH',
        body: JSON.stringify({ task_id: taskId, status }),
      }),
    onSuccess: (updated) => {
      qc.setQueryData(['student-roadmap'], updated);
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  if (isLoading) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Personalized Learning Roadmap</h1>
          <p className="text-sm text-muted mt-1">
            Week-by-week study plan built from your skill gaps — dynamically adapts as you complete or skip tasks.
          </p>
        </div>
        <Badge variant="highlight">Adaptive Plan</Badge>
      </div>

      <Card warm className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex-1 min-w-[220px] max-w-md">
          <Select
            label="Target Role for Roadmap"
            value={selectedRoleId}
            onChange={(e) => setSelectedRoleId(e.target.value)}
            options={[
              { value: '', label: '-- Use My Profile Target Role --' },
              ...roles.map((r) => ({ value: String(r.id), label: r.name })),
            ]}
          />
        </div>
        <Button
          variant="primary"
          onClick={() => generateMut.mutate()}
          loading={generateMut.isPending}
          icon={<Sparkles className="w-4 h-4" />}
        >
          {roadmap ? 'Regenerate Roadmap' : 'Generate Roadmap'}
        </Button>
      </Card>

      {!roadmap ? (
        <EmptyState
          title="No Learning Roadmap Generated Yet"
          description="Pick a target role above and click Generate Roadmap to build your week-by-week plan with free resources and mini-projects."
          icon={<Map className="w-6 h-6" />}
        />
      ) : (
        <>
          <Card className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <Badge variant="accent">{roadmap.target_role}</Badge>
              <h2 className="text-xl font-display font-extrabold mt-2">
                {roadmap.progress.completed} of {roadmap.progress.total_tasks} Tasks Completed
              </h2>
              <p className="text-xs text-muted mt-1">
                Skipped tasks: {roadmap.progress.skipped} · Check off tasks to track readiness.
              </p>
            </div>
            <ProgressRing value={roadmap.progress.completion_pct} size={112} label="Progress" />
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {roadmap.plan.map((week) => (
              <Card key={week.week} className="flex flex-col gap-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Badge variant="highlight">Week {week.week}</Badge>
                    <h3 className="text-lg font-display font-extrabold mt-1.5">{week.focus_skill}</h3>
                  </div>
                  <Badge variant={week.priority === 'High' ? 'danger' : 'warning'}>
                    {week.priority} Priority
                  </Badge>
                </div>

                <p className="text-xs text-muted bg-surface-warm p-2.5 rounded-[12px] nb-border">
                  <strong>Mini-Project:</strong> {week.mini_project}
                </p>

                <div className="flex flex-wrap gap-2">
                  {week.resources.map((res) => (
                    <a
                      key={res.title}
                      href={res.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-display font-bold text-accent hover:underline"
                    >
                      <ExternalLink className="w-3.5 h-3.5" /> {res.title}
                    </a>
                  ))}
                </div>

                <div className="flex flex-col gap-2 pt-2 border-t-2 border-ink/15">
                  {week.tasks.map((task) => {
                    const isDone = task.status === 'completed';
                    const isSkipped = task.status === 'skipped';
                    return (
                      <div
                        key={task.id}
                        className={`flex items-center justify-between gap-2 p-2.5 rounded-[12px] nb-border ${
                          isDone
                            ? 'bg-[#DCFCE7] text-[#14532D]'
                            : isSkipped
                            ? 'bg-surface-warm opacity-75'
                            : 'bg-surface'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() =>
                            toggleTaskMut.mutate({
                              taskId: task.id,
                              status: isDone ? 'pending' : 'completed',
                            })
                          }
                          className="flex items-center gap-2 text-left text-xs font-semibold flex-1 min-h-[36px]"
                        >
                          {isDone ? (
                            <CheckSquare className="w-4 h-4 shrink-0" />
                          ) : (
                            <Square className="w-4 h-4 shrink-0" />
                          )}
                          <span className={isDone ? 'line-through' : ''}>{task.title}</span>
                        </button>
                        <button
                          type="button"
                          title="Skip task"
                          onClick={() =>
                            toggleTaskMut.mutate({
                              taskId: task.id,
                              status: isSkipped ? 'pending' : 'skipped',
                            })
                          }
                          className="p-1.5 rounded-lg hover:bg-black/10 text-xs font-bold flex items-center gap-1"
                        >
                          <SkipForward className="w-3.5 h-3.5" />
                          {isSkipped ? 'Unskip' : 'Skip'}
                        </button>
                      </div>
                    );
                  })}
                </div>

                {week.adapted_note && (
                  <div className="text-xs font-bold text-accent">{week.adapted_note}</div>
                )}
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
};
