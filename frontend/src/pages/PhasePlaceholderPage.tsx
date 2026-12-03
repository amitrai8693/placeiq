import React from 'react';
import { Card, Badge, StatCard } from '../components/ui';
import { Briefcase, Gauge, Sparkles, Target } from 'lucide-react';

export const PhasePlaceholderPage: React.FC<{ title: string; subtitle: string }> = ({
  title,
  subtitle,
}) => (
  <div className="flex flex-col gap-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="text-3xl font-display font-extrabold">{title}</h1>
        <p className="text-sm text-muted mt-1">{subtitle}</p>
      </div>
      <Badge variant="highlight">PlaceIQ Neo-Brutalist Shell</Badge>
    </div>

    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <StatCard label="Placement Score" value="84%" delta="Ready" deltaTone="positive" highlight icon={<Gauge className="w-4 h-4" />} />
      <StatCard label="Open Drives" value="12" delta="Campus Active" icon={<Briefcase className="w-4 h-4" />} />
      <StatCard label="Target Role Match" value="78%" delta="SDE-1" icon={<Target className="w-4 h-4" />} />
      <StatCard label="AI Modules" value="Online" delta="Ready" accent icon={<Sparkles className="w-4 h-4" />} />
    </div>

    <Card>
      <h2 className="text-lg font-display font-extrabold mb-2">Workspace Ready</h2>
      <p className="text-sm text-muted">
        Role-based layout, neo-brutalist component tokens, theme switcher, and accessibility controls are active.
      </p>
    </Card>
  </div>
);
