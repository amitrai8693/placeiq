import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { Badge, Button, Card, EmptyState, Skeleton } from '../../components/ui';
import { apiFetch } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface NotifData {
  unread_count: number;
  items: Array<{
    id: number;
    title: string;
    body: string;
    type: string;
    is_read: boolean;
    created_at: string;
  }>;
}

export const NotificationsPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const { data, isLoading } = useQuery<NotifData>({
    queryKey: ['notifications'],
    queryFn: () => apiFetch<NotifData>('/common/notifications'),
  });

  const readMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/common/notifications/${id}/read`, { method: 'PATCH' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const readAllMut = useMutation({
    mutationFn: () => apiFetch('/common/notifications/read-all', { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notifications'] });
      showToast('All notifications marked as read.', 'success');
    },
  });

  if (isLoading || !data) return <Skeleton className="h-80 w-full" />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold">Notification Center</h1>
          <p className="text-sm text-muted mt-1">
            In-app & mock-email campus drive alerts, application updates, and TPO nudges.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="accent">{data.unread_count} Unread</Badge>
          {data.unread_count > 0 && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => readAllMut.mutate()}
              icon={<CheckCheck className="w-4 h-4" />}
            >
              Mark All Read
            </Button>
          )}
        </div>
      </div>

      {data.items.length === 0 ? (
        <EmptyState title="All Caught Up" description="You have no notifications right now." icon={<Bell className="w-6 h-6" />} />
      ) : (
        <div className="flex flex-col gap-3">
          {data.items.map((n) => (
            <Card key={n.id} warm={!n.is_read} className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <h2 className="font-display font-extrabold text-base">{n.title}</h2>
                  {!n.is_read && <Badge variant="highlight">New</Badge>}
                </div>
                <p className="text-sm text-muted mt-1">{n.body}</p>
                <div className="text-[11px] text-muted mt-1.5">{new Date(n.created_at).toLocaleString()}</div>
              </div>
              {!n.is_read && (
                <Button size="sm" variant="secondary" onClick={() => readMut.mutate(n.id)}>
                  Mark Read
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
