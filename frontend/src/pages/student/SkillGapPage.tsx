import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { Compass, Map } from 'lucide-react';
import { Badge, Button, Card, ProgressRing, Select, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface RoleOption {
  id: number;
  name: string;
  required_skills: string[];
  avg_salary_lpa: number;
  description: string;
}

interface SkillGapData {
  role: RoleOption;
  readiness_pct: number;
  summary: { have: number; partial: number; missing: number };
  items: Array<{
    skill: string;
    current_level: number;
    target_level: number;
    status: 'have' | 'partial' | 'missing';
    priority: 'High' | 'Medium' | 'Low';
  }>;
  radar: Array<{ skill: string; current: number; required: number }>;
}

export const SkillGapPage: React.FC = () => {
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');

  const { data: roles = [] } = useQuery<RoleOption[]>({
    queryKey: ['roles-catalog'],
    queryFn: () => apiFetch<RoleOption[]>('/roles'),
  });

  const { data: gap, isLoading } = useQuery<SkillGapData>({
    queryKey: ['skill-gap', selectedRoleId],
    queryFn: () =>
      apiFetch<SkillGapData>(
        selectedRoleId ? `/roles/skill-gap?role_id=${selectedRoleId}` : '/roles/skill-gap'
      ),
  });

  if (isLoading || !gap) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Skill Gap Analysis</h1>
          <p className="text-sm text-muted mt-1">
            Compare your verified skill levels against industry role benchmarks.
          </p>
        </div>
        <Link to={`/student/roadmap?roleId=${gap.role.id}`}>
          <Button variant="highlight" icon={<Map className="w-4 h-4" />}>
            Generate Learning Roadmap
          </Button>
        </Link>
      </div>

      <Card warm className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
        <div className="md:col-span-5">
          <Select
            label="Target Career Role"
            value={selectedRoleId || String(gap.role.id)}
            onChange={(e) => setSelectedRoleId(e.target.value)}
            options={roles.map((r) => ({
              value: String(r.id),
              label: `${r.name} (Avg ${r.avg_salary_lpa} LPA)`,
            }))}
          />
          <p className="text-xs text-muted mt-2">{gap.role.description}</p>
        </div>

        <div className="md:col-span-3 flex justify-center">
          <ProgressRing value={gap.readiness_pct} size={116} label="Role Fit" />
        </div>

        <div className="md:col-span-4 grid grid-cols-3 gap-2 text-center">
          <div className="p-3 rounded-card bg-surface nb-border">
            <div className="text-xl font-display font-extrabold text-success">{gap.summary.have}</div>
            <div className="text-[11px] font-bold uppercase text-muted">Have</div>
          </div>
          <div className="p-3 rounded-card bg-surface nb-border">
            <div className="text-xl font-display font-extrabold text-warning">{gap.summary.partial}</div>
            <div className="text-[11px] font-bold uppercase text-muted">Partial</div>
          </div>
          <div className="p-3 rounded-card bg-surface nb-border">
            <div className="text-xl font-display font-extrabold text-danger">{gap.summary.missing}</div>
            <div className="text-[11px] font-bold uppercase text-muted">Missing</div>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-6">
          <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
            <Compass className="w-5 h-5 text-accent" /> Competency Radar
          </h2>
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={gap.radar}>
                <PolarGrid />
                <PolarAngleAxis dataKey="skill" tick={{ fontSize: 11 }} />
                <PolarRadiusAxis domain={[0, 5]} />
                <Tooltip />
                <Radar
                  name="Required (L4)"
                  dataKey="required"
                  stroke="#111111"
                  fill="#FFE04D"
                  fillOpacity={0.35}
                />
                <Radar
                  name="Your Level"
                  dataKey="current"
                  stroke="#C8173F"
                  fill="#C8173F"
                  fillOpacity={0.55}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-6">
          <h2 className="text-lg font-display font-extrabold mb-3">Skill Priority Matrix</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b-2 border-ink bg-surface-warm text-left text-xs uppercase font-display">
                  <th className="p-3">Skill</th>
                  <th className="p-3">Level</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Priority</th>
                </tr>
              </thead>
              <tbody>
                {gap.items.map((item) => (
                  <tr key={item.skill} className="border-b border-ink/15 last:border-0">
                    <td className="p-3 font-bold">{item.skill}</td>
                    <td className="p-3">
                      {item.current_level} / {item.target_level}
                    </td>
                    <td className="p-3">
                      <Badge
                        variant={
                          item.status === 'have'
                            ? 'success'
                            : item.status === 'partial'
                            ? 'warning'
                            : 'danger'
                        }
                      >
                        {item.status.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="p-3 font-display font-bold text-xs">{item.priority}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
};
