import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Award } from 'lucide-react';
import { Badge, Card, Input, Select, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';

interface AlumniStory {
  id: number;
  name: string;
  batch: number;
  branch: string;
  company: string;
  package_lpa: number;
  story: string;
  interview_tips: string;
}

export const AlumniStoriesPage: React.FC = () => {
  const [branch, setBranch] = useState('');
  const [company, setCompany] = useState('');

  const { data: stories = [], isLoading } = useQuery<AlumniStory[]>({
    queryKey: ['alumni-stories', branch, company],
    queryFn: () =>
      apiFetch<AlumniStory[]>(`/common/alumni?branch=${branch}&company=${encodeURIComponent(company)}`),
  });

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-display font-extrabold">Alumni Placement Stories</h1>
        <p className="text-sm text-muted mt-1">Real preparation blueprints and interview tips from recent campus hires.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
        <Select
          label="Filter by Branch"
          value={branch}
          onChange={(e) => setBranch(e.target.value)}
          options={[
            { value: '', label: 'All Branches' },
            ...['CSE', 'IT', 'ECE', 'EEE', 'ME', 'CE'].map((b) => ({ value: b, label: b })),
          ]}
        />
        <Input
          label="Filter by Company"
          value={company}
          onChange={(e) => setCompany(e.target.value)}
          placeholder="e.g. TechCorp, Veloce..."
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-80 w-full" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {stories.map((s) => (
            <Card key={s.id} className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-lg font-display font-extrabold flex items-center gap-2">
                    <Award className="w-4 h-4 text-accent" /> {s.name}
                  </h2>
                  <div className="text-xs text-muted">
                    {s.branch} Batch {s.batch} · {s.company}
                  </div>
                </div>
                <Badge variant="highlight">{s.package_lpa} LPA</Badge>
              </div>
              <p className="text-sm">{s.story}</p>
              <div className="p-3 rounded-card bg-surface-warm nb-border text-xs">
                <strong>Interview Tips:</strong> {s.interview_tips}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
