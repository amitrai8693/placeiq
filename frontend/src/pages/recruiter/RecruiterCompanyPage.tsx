import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Save } from 'lucide-react';
import { Button, Card, Input, Skeleton, Textarea } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface CompanyData {
  id: number;
  name: string;
  industry: string;
  website: string;
  description: string;
}

export const RecruiterCompanyPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const { data, isLoading } = useQuery<CompanyData>({
    queryKey: ['recruiter-company'],
    queryFn: () => apiFetch<CompanyData>('/recruiter/company'),
  });

  const [form, setForm] = useState({ name: '', industry: '', website: '', description: '' });

  useEffect(() => {
    if (data) {
      setForm({
        name: data.name,
        industry: data.industry,
        website: data.website,
        description: data.description,
      });
    }
  }, [data]);

  const saveMut = useMutation({
    mutationFn: () =>
      apiFetch('/recruiter/company', {
        method: 'PUT',
        body: JSON.stringify(form),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['recruiter-company'] });
      showToast('Company profile updated!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  if (isLoading) return <Skeleton className="h-80 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-display font-extrabold">Company Profile</h1>
        <p className="text-sm text-muted mt-1">Manage how students see your organization on campus drives.</p>
      </div>
      <Card>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
          className="grid grid-cols-1 sm:grid-cols-2 gap-4"
        >
          <Input label="Company Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
          <Input label="Industry" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} required />
          <div className="sm:col-span-2">
            <Input label="Website" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <Textarea label="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={4} />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" loading={saveMut.isPending} icon={<Save className="w-4 h-4" />}>
              Save Company Profile
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
