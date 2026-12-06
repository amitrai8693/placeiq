import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowDown, ArrowUp, Edit3, Film, Plus, Star, Trash2, Upload } from 'lucide-react';
import { Badge, Button, Card, Input, Modal, Skeleton } from '../ui';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';
import { AlumniVideoItem } from '../timscdr/MeetOurAlumniShowcase';

const DEFAULT_BG = 'https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg';

export const AdminAlumniVideosPanel: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();

  const [sourceMode, setSourceMode] = useState<'url' | 'upload'>('url');
  const [form, setForm] = useState({
    alumni_name: '',
    batch_label: 'MCA Alumni',
    current_company: '',
    current_designation: '',
    video_url: '',
    background_image_url: DEFAULT_BG,
    display_order: 1,
    is_featured: false,
  });
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [editing, setEditing] = useState<AlumniVideoItem | null>(null);

  const { data, isLoading } = useQuery<{ items: AlumniVideoItem[] }>({
    queryKey: ['admin-alumni-videos'],
    queryFn: () => apiFetch('/timscdr/admin/alumni-videos'),
  });

  const videos = data?.items ?? [];

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ['admin-alumni-videos'] });
    qc.invalidateQueries({ queryKey: ['timscdr-alumni-videos'] });
  };

  const createUrlMut = useMutation({
    mutationFn: () =>
      apiFetch<AlumniVideoItem>('/timscdr/admin/alumni-videos', {
        method: 'POST',
        body: JSON.stringify(form),
      }),
    onSuccess: () => {
      invalidateAll();
      setForm({
        alumni_name: '',
        batch_label: 'MCA Alumni',
        current_company: '',
        current_designation: '',
        video_url: '',
        background_image_url: DEFAULT_BG,
        display_order: videos.length + 1,
        is_featured: false,
      });
      showToast('Alumni video added to Overview showcase!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!uploadFile) throw new Error('Please choose a video file (.mp4, .webm, .mov).');
      const fd = new FormData();
      fd.append('file', uploadFile);
      fd.append('alumni_name', form.alumni_name);
      fd.append('batch_label', form.batch_label);
      fd.append('current_company', form.current_company);
      fd.append('current_designation', form.current_designation);
      fd.append('background_image_url', form.background_image_url || DEFAULT_BG);
      fd.append('display_order', String(form.display_order || 1));
      fd.append('is_featured', String(form.is_featured));

      const token = localStorage.getItem('placeiq_access_token');
      const res = await fetch(`${getApiBase()}/timscdr/admin/alumni-videos/upload`, {
        method: 'POST',
        credentials: 'include',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!res.ok) {
        let msg = 'Video upload failed.';
        try {
          const j = await res.json();
          if (j?.message) msg = j.message;
        } catch {
          // ignore
        }
        throw new Error(msg);
      }
      return res.json();
    },
    onSuccess: () => {
      invalidateAll();
      setUploadFile(null);
      setForm({
        alumni_name: '',
        batch_label: 'MCA Alumni',
        current_company: '',
        current_designation: '',
        video_url: '',
        background_image_url: DEFAULT_BG,
        display_order: videos.length + 1,
        is_featured: false,
      });
      showToast('Alumni video uploaded and published!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Partial<AlumniVideoItem> }) =>
      apiFetch(`/timscdr/admin/alumni-videos/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      invalidateAll();
      setEditing(null);
      showToast('Alumni video updated.', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const reorderMut = useMutation({
    mutationFn: (orderedIds: number[]) =>
      apiFetch('/timscdr/admin/alumni-videos/reorder', {
        method: 'PATCH',
        body: JSON.stringify({ ordered_ids: orderedIds }),
      }),
    onSuccess: () => {
      invalidateAll();
      showToast('Video order updated.', 'info');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/timscdr/admin/alumni-videos/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      invalidateAll();
      showToast('Alumni video removed.', 'info');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const moveItem = (idx: number, dir: -1 | 1) => {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= videos.length) return;
    const ids = videos.map((v) => v.id);
    [ids[idx], ids[nextIdx]] = [ids[nextIdx], ids[idx]];
    reorderMut.mutate(ids);
  };

  if (isLoading) return <Skeleton className="h-80 w-full" />;

  return (
    <div className="flex flex-col gap-5">
      <Card className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display font-extrabold text-lg flex items-center gap-2">
              <Film className="w-5 h-5 text-accent" /> Add Meet Our Alumni Video
            </h2>
            <p className="text-xs text-muted mt-0.5">
              Upload an MP4/WebM video or link a YouTube/Vimeo alumni video for the Overview showcase.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant={sourceMode === 'url' ? 'primary' : 'secondary'}
              onClick={() => setSourceMode('url')}
            >
              YouTube / Vimeo / URL
            </Button>
            <Button
              size="sm"
              variant={sourceMode === 'upload' ? 'primary' : 'secondary'}
              onClick={() => setSourceMode('upload')}
              icon={<Upload className="w-3.5 h-3.5" />}
            >
              Upload Video File
            </Button>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (sourceMode === 'upload') {
              uploadMut.mutate();
            } else {
              createUrlMut.mutate();
            }
          }}
          className="grid grid-cols-1 md:grid-cols-2 gap-3"
        >
          <Input
            label="Alumni Full Name"
            placeholder="e.g. Mr. Nitin Singh"
            value={form.alumni_name}
            onChange={(e) => setForm({ ...form, alumni_name: e.target.value })}
            required
          />
          <Input
            label="MCA Graduation Batch"
            placeholder="e.g. MCA Batch 2005-2008"
            value={form.batch_label}
            onChange={(e) => setForm({ ...form, batch_label: e.target.value })}
            required
          />
          <Input
            label="Current Company"
            placeholder="e.g. L&T Infotech (LTI)"
            value={form.current_company}
            onChange={(e) => setForm({ ...form, current_company: e.target.value })}
          />
          <Input
            label="Current Designation"
            placeholder="e.g. Process Consultant"
            value={form.current_designation}
            onChange={(e) => setForm({ ...form, current_designation: e.target.value })}
          />

          {sourceMode === 'url' ? (
            <Input
              label="Video URL (YouTube, Vimeo, or MP4)"
              placeholder="https://www.youtube.com/watch?v=... or https://.../video.mp4"
              value={form.video_url}
              onChange={(e) => setForm({ ...form, video_url: e.target.value })}
              required
            />
          ) : (
            <label className="flex flex-col gap-1.5 text-xs font-display font-bold">
              <span>Upload Video File (.mp4, .webm, .mov, max 50 MB)</span>
              <input
                type="file"
                accept="video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov,.m4v"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="min-h-[42px] px-3 py-2 rounded-[12px] bg-surface nb-border text-xs"
                required
              />
            </label>
          )}

          <Input
            label="Campus Background Image URL"
            value={form.background_image_url}
            onChange={(e) => setForm({ ...form, background_image_url: e.target.value })}
          />

          <div className="flex flex-wrap items-center gap-4 md:col-span-2">
            <div className="w-32">
              <Input
                label="Order"
                type="number"
                min={1}
                value={form.display_order}
                onChange={(e) => setForm({ ...form, display_order: Number(e.target.value) || 1 })}
              />
            </div>
            <label className="flex items-center gap-2 text-xs font-display font-bold cursor-pointer mt-5">
              <input
                type="checkbox"
                checked={form.is_featured}
                onChange={(e) => setForm({ ...form, is_featured: e.target.checked })}
                className="w-4 h-4 accent-[#C8173F]"
              />
              <span>Featured Alumni (Shown First)</span>
            </label>
            <div className="ml-auto mt-4">
              <Button
                type="submit"
                loading={createUrlMut.isPending || uploadMut.isPending}
                icon={<Plus className="w-4 h-4" />}
              >
                {sourceMode === 'upload' ? 'Upload & Publish Video' : 'Add Alumni Video'}
              </Button>
            </div>
          </div>
        </form>
      </Card>

      <Card className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h3 className="font-display font-extrabold text-base">Manage Showcase Videos ({videos.length})</h3>
          <Badge variant="neutral">Auto-cycles on Student Overview</Badge>
        </div>
        {videos.length === 0 ? (
          <p className="text-xs text-muted py-4">No alumni videos configured yet.</p>
        ) : (
          <div className="flex flex-col gap-2.5">
            {videos.map((v, idx) => (
              <div
                key={v.id}
                className="p-3.5 rounded-[14px] bg-surface-warm nb-border flex flex-wrap items-center justify-between gap-3"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-display font-extrabold text-sm">{v.alumni_name}</span>
                    <Badge variant="highlight">{v.batch_label}</Badge>
                    <Badge variant="neutral">{v.video_type.toUpperCase()}</Badge>
                    {v.is_featured && <Badge variant="accent">Featured</Badge>}
                    {!v.is_active && <Badge variant="danger">Hidden</Badge>}
                  </div>
                  <div className="text-xs text-muted mt-0.5 truncate">
                    {[v.current_designation, v.current_company].filter(Boolean).join(' · ') || 'TIMSCDR Alumni'} — Order #{v.display_order}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={idx === 0 || reorderMut.isPending}
                    onClick={() => moveItem(idx, -1)}
                    aria-label={`Move ${v.alumni_name} up`}
                    icon={<ArrowUp className="w-3.5 h-3.5" />}
                  >
                    Up
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={idx === videos.length - 1 || reorderMut.isPending}
                    onClick={() => moveItem(idx, 1)}
                    aria-label={`Move ${v.alumni_name} down`}
                    icon={<ArrowDown className="w-3.5 h-3.5" />}
                  >
                    Down
                  </Button>
                  <Button
                    size="sm"
                    variant={v.is_featured ? 'highlight' : 'secondary'}
                    onClick={() => updateMut.mutate({ id: v.id, payload: { is_featured: !v.is_featured } })}
                    icon={<Star className="w-3.5 h-3.5" />}
                  >
                    {v.is_featured ? 'Featured' : 'Feature'}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setEditing(v)}
                    icon={<Edit3 className="w-3.5 h-3.5" />}
                  >
                    Edit
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => deleteMut.mutate(v.id)}
                    icon={<Trash2 className="w-3.5 h-3.5" />}
                  >
                    Remove
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={Boolean(editing)} onClose={() => setEditing(null)} title="Edit Alumni Video">
        {editing && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateMut.mutate({
                id: editing.id,
                payload: {
                  alumni_name: editing.alumni_name,
                  batch_label: editing.batch_label,
                  current_company: editing.current_company,
                  current_designation: editing.current_designation,
                  video_url: editing.video_url,
                  background_image_url: editing.background_image_url,
                  display_order: editing.display_order,
                  is_featured: editing.is_featured,
                  is_active: editing.is_active,
                },
              });
            }}
            className="flex flex-col gap-3"
          >
            <Input
              label="Alumni Full Name"
              value={editing.alumni_name}
              onChange={(e) => setEditing({ ...editing, alumni_name: e.target.value })}
              required
            />
            <Input
              label="MCA Batch"
              value={editing.batch_label}
              onChange={(e) => setEditing({ ...editing, batch_label: e.target.value })}
              required
            />
            <Input
              label="Current Company"
              value={editing.current_company}
              onChange={(e) => setEditing({ ...editing, current_company: e.target.value })}
            />
            <Input
              label="Current Designation"
              value={editing.current_designation}
              onChange={(e) => setEditing({ ...editing, current_designation: e.target.value })}
            />
            <Input
              label="Video URL"
              value={editing.video_url}
              onChange={(e) => setEditing({ ...editing, video_url: e.target.value })}
              required
            />
            <Input
              label="Campus Background Image URL"
              value={editing.background_image_url}
              onChange={(e) => setEditing({ ...editing, background_image_url: e.target.value })}
            />
            <div className="flex flex-wrap items-center gap-4">
              <label className="flex items-center gap-2 text-xs font-display font-bold cursor-pointer">
                <input
                  type="checkbox"
                  checked={editing.is_featured}
                  onChange={(e) => setEditing({ ...editing, is_featured: e.target.checked })}
                />
                <span>Featured</span>
              </label>
              <label className="flex items-center gap-2 text-xs font-display font-bold cursor-pointer">
                <input
                  type="checkbox"
                  checked={editing.is_active}
                  onChange={(e) => setEditing({ ...editing, is_active: e.target.checked })}
                />
                <span>Active on Overview</span>
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Button>
              <Button type="submit" loading={updateMut.isPending}>
                Save Changes
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
