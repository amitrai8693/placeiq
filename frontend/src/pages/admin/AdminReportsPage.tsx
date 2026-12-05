import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, Download, FileSpreadsheet, FileText, Megaphone } from 'lucide-react';
import { Badge, Button, Card, Input, Skeleton, Textarea } from '../../components/ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface AnnouncementItem {
  id: number;
  title: string;
  body: string;
  event_date?: string | null;
  category: string;
  created_at: string;
}

export const AdminReportsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [eventDate, setEventDate] = useState('');

  const { data: announcements = [], isLoading } = useQuery<AnnouncementItem[]>({
    queryKey: ['admin-announcements'],
    queryFn: () => apiFetch<AnnouncementItem[]>('/tpo/announcements'),
  });

  const postMut = useMutation({
    mutationFn: () =>
      apiFetch('/tpo/announcements', {
        method: 'POST',
        body: JSON.stringify({
          title,
          body,
          event_date: eventDate ? `${eventDate}T09:00:00Z` : null,
          category: 'Announcement',
        }),
      }),
    onSuccess: () => {
      setTitle('');
      setBody('');
      setEventDate('');
      qc.invalidateQueries({ queryKey: ['admin-announcements'] });
      showToast('Announcement published to placement calendar!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const downloadReport = async (format: 'xlsx' | 'pdf') => {
    try {
      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/tpo/reports/export?format=${format}`, {
        credentials: 'include',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error('Report export failed');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `PlaceIQ_Placement_Report.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      showToast(`Exported ${format.toUpperCase()} placement report!`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Export failed', 'error');
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-display font-extrabold">Reports, Exports & Calendar</h1>
        <p className="text-sm text-muted mt-1">
          Download executive Excel & PDF summaries and publish campus placement announcements.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <Card warm className="flex flex-col justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-11 h-11 rounded-[14px] bg-highlight text-[#111111] nb-border flex items-center justify-center shrink-0">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-display font-extrabold">Excel Workbook (.xlsx)</h2>
              <p className="text-xs text-muted mt-1">
                Multi-sheet export covering Executive KPIs, Branch-Wise placement rates, and Company-Wise hires.
              </p>
            </div>
          </div>
          <Button variant="primary" onClick={() => downloadReport('xlsx')} icon={<Download className="w-4 h-4" />}>
            Download Excel Report
          </Button>
        </Card>

        <Card warm className="flex flex-col justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-11 h-11 rounded-[14px] bg-accent text-white nb-border flex items-center justify-center shrink-0">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-display font-extrabold">Official PDF Summary</h2>
              <p className="text-xs text-muted mt-1">
                Print-ready placement report formatted for college leadership and accreditation audits.
              </p>
            </div>
          </div>
          <Button variant="secondary" onClick={() => downloadReport('pdf')} icon={<Download className="w-4 h-4" />}>
            Download PDF Report
          </Button>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5">
          <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
            <Megaphone className="w-5 h-5 text-accent" /> Post Announcement
          </h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              postMut.mutate();
            }}
            className="flex flex-col gap-3"
          >
            <Input label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required />
            <Input
              label="Calendar Event Date (Optional)"
              type="date"
              value={eventDate}
              onChange={(e) => setEventDate(e.target.value)}
            />
            <Textarea label="Details" value={body} onChange={(e) => setBody(e.target.value)} required />
            <Button type="submit" loading={postMut.isPending}>
              Publish Announcement
            </Button>
          </form>
        </Card>

        <Card className="lg:col-span-7">
          <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
            <Calendar className="w-5 h-5 text-accent" /> Placement Calendar & Notices
          </h2>
          {isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : (
            <div className="flex flex-col gap-3">
              {announcements.map((a) => (
                <div key={a.id} className="p-3.5 rounded-card bg-surface-warm nb-border">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-display font-bold text-sm">{a.title}</span>
                    <Badge variant="highlight">{a.category}</Badge>
                  </div>
                  <p className="text-xs text-muted mt-1">{a.body}</p>
                  {a.event_date && (
                    <div className="text-[11px] font-bold text-accent mt-1.5">
                      Scheduled: {new Date(a.event_date).toLocaleDateString()}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
