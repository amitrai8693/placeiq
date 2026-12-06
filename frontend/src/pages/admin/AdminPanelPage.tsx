import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Download,
  Film,
  KeyRound,
  LogOut,
  MailCheck,
  RefreshCw,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Unlink,
  UserPlus,
  Users,
} from 'lucide-react';
import { Badge, Button, Card, Input, Modal, Select, Skeleton, Table, Column } from '../../components/ui';
import { AdminAlumniVideosPanel } from '../../components/admin/AdminAlumniVideosPanel';
import { apiFetch, getApiBase } from '../../lib/api';
import { useToast } from '../../context/ToastContext';

interface TpoRow {
  id: number;
  name: string;
  email: string;
  status: string;
  is_active: boolean;
  is_email_verified: boolean;
  designation: string;
  department: string;
  phone: string;
  last_login_at: string | null;
}

interface UserRow {
  id: number;
  name: string;
  email: string | null;
  role: string;
  status: string;
  is_active: boolean;
  is_email_verified: boolean;
  roll_no: string | null;
  batch_division: string | null;
  profile_claimed: boolean | null;
}

interface AuditRow {
  id: number;
  actor_user_id: number | null;
  action: string;
  target_type: string;
  target_id: string;
  ip_address: string;
  details: Record<string, unknown>;
  created_at: string;
}

interface EmailDeliveryRow {
  id: number;
  to_email_masked: string;
  subject: string;
  provider: string;
  delivery_status: string;
  attempts: number;
  last_error: string;
  created_at: string;
}

export const AdminPanelPage: React.FC = () => {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const [tab, setTab] = useState<'tpos' | 'users' | 'audit' | 'settings' | 'alumni-videos'>('tpos');

  // Add TPO modal
  const [addOpen, setAddOpen] = useState(false);
  const [tpoForm, setTpoForm] = useState({
    name: '',
    designation: 'Placement Officer',
    department: 'Training & Placement',
    phone: '',
    email: '',
  });

  // User filter state
  const [userSearch, setUserSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [auditFilter, setAuditFilter] = useState('');

  // Step-up password modal state
  const [stepUp, setStepUp] = useState<{
    title: string;
    description: string;
    onConfirm: (adminPassword: string) => Promise<void>;
  } | null>(null);
  const [stepUpPassword, setStepUpPassword] = useState('');
  const [stepUpLoading, setStepUpLoading] = useState(false);

  const { data: tpos = [], isLoading: tposLoading } = useQuery<TpoRow[]>({
    queryKey: ['admin-tpos'],
    queryFn: () => apiFetch('/admin/tpo'),
  });

  const { data: usersData, isLoading: usersLoading } = useQuery<{ items: UserRow[]; total: number }>({
    queryKey: ['admin-users', userSearch, roleFilter],
    queryFn: () =>
      apiFetch(`/admin/users?q=${encodeURIComponent(userSearch)}&role=${encodeURIComponent(roleFilter)}`),
    enabled: tab === 'users',
  });

  const { data: auditLogs = [] } = useQuery<AuditRow[]>({
    queryKey: ['admin-audit-logs', auditFilter],
    queryFn: () => apiFetch(`/admin/audit-logs?action=${encodeURIComponent(auditFilter)}`),
    enabled: tab === 'audit',
  });

  const { data: emailLogs = [] } = useQuery<EmailDeliveryRow[]>({
    queryKey: ['admin-email-logs'],
    queryFn: () => apiFetch('/admin/email-logs'),
    enabled: tab === 'audit',
  });

  const { data: sysSettings } = useQuery<{
    otp_expiry_minutes: number;
    admin_otp_expiry_minutes: number;
    max_otps_per_email_per_hour: number;
    max_otps_per_ip_per_day: number;
    maintenance_mode: boolean;
  }>({
    queryKey: ['admin-settings'],
    queryFn: () => apiFetch('/admin/settings'),
    enabled: tab === 'settings',
  });

  const [settingsForm, setSettingsForm] = useState({
    otp_expiry_minutes: 5,
    admin_otp_expiry_minutes: 3,
    max_otps_per_email_per_hour: 5,
    max_otps_per_ip_per_day: 20,
    maintenance_mode: false,
  });

  React.useEffect(() => {
    if (sysSettings) {
      setSettingsForm(sysSettings);
    }
  }, [sysSettings]);

  const addTpoMut = useMutation({
    mutationFn: () =>
      apiFetch('/admin/tpo', {
        method: 'POST',
        body: JSON.stringify(tpoForm),
      }),
    onSuccess: () => {
      setAddOpen(false);
      setTpoForm({ name: '', designation: 'Placement Officer', department: 'Training & Placement', phone: '', email: '' });
      qc.invalidateQueries({ queryKey: ['admin-tpos'] });
      showToast('TPO created and 24-hour invite emailed!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const tpoStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: 'ACTIVE' | 'DISABLED' }) =>
      apiFetch(`/admin/tpo/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-tpos'] });
      showToast('TPO status updated.', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const resendInviteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/admin/tpo/${id}/resend-invite`, { method: 'POST' }),
    onSuccess: () => showToast('Invite email resent (valid for 24 hours).', 'info'),
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const userStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: 'ACTIVE' | 'DISABLED' }) =>
      apiFetch(`/admin/users/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-users'] });
      showToast('User status updated.', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const triggerResetMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/admin/users/${id}/trigger-reset`, { method: 'POST' }),
    onSuccess: () => showToast('Password reset OTP emailed to user.', 'info'),
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const runStepUp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!stepUp) return;
    setStepUpLoading(true);
    try {
      await stepUp.onConfirm(stepUpPassword);
      setStepUp(null);
      setStepUpPassword('');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Action failed', 'error');
    } finally {
      setStepUpLoading(false);
    }
  };

  const exportAuditCsv = async () => {
    const token = localStorage.getItem('placeiq_access_token');
    const res = await fetch(`${getApiBase()}/admin/audit-logs/export?action=${encodeURIComponent(auditFilter)}`, {
      credentials: 'include',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      showToast('Failed to export audit logs', 'error');
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'placeiq_audit_logs.csv';
    a.click();
    URL.revokeObjectURL(url);
    showToast('Audit logs CSV exported!', 'success');
  };

  const tpoCols: Column<TpoRow>[] = [
    { key: 'name', header: 'TPO Name', render: (r) => <span className="font-display font-bold">{r.name}</span> },
    { key: 'email', header: 'Gmail', render: (r) => <span className="text-xs font-mono">{r.email}</span> },
    { key: 'dept', header: 'Designation / Dept', render: (r) => <span className="text-xs">{r.designation} · {r.department}</span> },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <Badge variant={r.status === 'ACTIVE' ? 'success' : r.status === 'INVITED' ? 'highlight' : 'danger'}>
          {r.status}
        </Badge>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div className="flex flex-wrap gap-1.5">
          {r.status === 'INVITED' && (
            <Button size="sm" variant="secondary" onClick={() => resendInviteMut.mutate(r.id)} icon={<RefreshCw className="w-3.5 h-3.5" />}>
              Resend Invite
            </Button>
          )}
          {r.status !== 'INVITED' && (
            <Button
              size="sm"
              variant={r.status === 'ACTIVE' ? 'secondary' : 'highlight'}
              onClick={() => tpoStatusMut.mutate({ id: r.id, status: r.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE' })}
            >
              {r.status === 'ACTIVE' ? 'Deactivate' : 'Reactivate'}
            </Button>
          )}
          <Button
            size="sm"
            variant="danger"
            onClick={() =>
              setStepUp({
                title: `Delete TPO ${r.name}`,
                description: 'Confirm your Admin password to permanently delete this TPO account.',
                onConfirm: async (pw) => {
                  await apiFetch(`/admin/tpo/${r.id}`, {
                    method: 'DELETE',
                    body: JSON.stringify({ admin_password: pw }),
                  });
                  qc.invalidateQueries({ queryKey: ['admin-tpos'] });
                  showToast('TPO account deleted.', 'info');
                },
              })
            }
            icon={<Trash2 className="w-3.5 h-3.5" />}
          >
            Delete
          </Button>
        </div>
      ),
    },
  ];

  const userCols: Column<UserRow>[] = [
    { key: 'name', header: 'Name', render: (r) => <span className="font-display font-bold">{r.name}</span> },
    { key: 'email', header: 'Gmail', render: (r) => <span className="text-xs font-mono">{r.email || 'Unclaimed'}</span> },
    { key: 'role', header: 'Role', render: (r) => <Badge variant="neutral">{r.role}</Badge> },
    {
      key: 'roll',
      header: 'Roster',
      render: (r) =>
        r.roll_no ? (
          <span className="text-xs font-mono">
            Batch {r.batch_division} · Roll {r.roll_no} ({r.profile_claimed ? 'Claimed' : 'Unclaimed'})
          </span>
        ) : (
          <span className="text-xs text-muted">—</span>
        ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <Badge variant={r.status === 'ACTIVE' ? 'success' : r.status === 'DISABLED' ? 'danger' : 'warning'}>
          {r.status}
        </Badge>
      ),
    },
    {
      key: 'actions',
      header: 'Admin Controls',
      render: (r) => (
        <div className="flex flex-wrap gap-1.5">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => userStatusMut.mutate({ id: r.id, status: r.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE' })}
          >
            {r.status === 'ACTIVE' ? 'Disable' : 'Activate'}
          </Button>
          {r.email && (
            <Button size="sm" variant="secondary" onClick={() => triggerResetMut.mutate(r.id)} icon={<KeyRound className="w-3.5 h-3.5" />}>
              Reset PW
            </Button>
          )}
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              setStepUp({
                title: `Force Logout ${r.name}`,
                description: 'Confirm your Admin password to revoke all active sessions for this user.',
                onConfirm: async (pw) => {
                  await apiFetch(`/admin/users/${r.id}/force-logout`, {
                    method: 'POST',
                    body: JSON.stringify({ admin_password: pw }),
                  });
                  showToast('User forced out of all sessions.', 'info');
                },
              })
            }
            icon={<LogOut className="w-3.5 h-3.5" />}
          >
            Force Logout
          </Button>
          {r.role === 'STUDENT' && r.profile_claimed && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                setStepUp({
                  title: `Unlink Roll ${r.roll_no}`,
                  description: 'Confirm Admin password to reset this claimed roll number so the rightful student can register.',
                  onConfirm: async (pw) => {
                    await apiFetch(`/admin/students/${r.id}/unlink-roll`, {
                      method: 'POST',
                      body: JSON.stringify({ admin_password: pw }),
                    });
                    qc.invalidateQueries({ queryKey: ['admin-users'] });
                    showToast('Roll number unlinked cleanly.', 'info');
                  },
                })
              }
              icon={<Unlink className="w-3.5 h-3.5" />}
            >
              Unlink Roll
            </Button>
          )}
          <Button
            size="sm"
            variant="danger"
            onClick={() =>
              setStepUp({
                title: `Delete ${r.name}`,
                description: 'Confirm Admin password to permanently delete this user.',
                onConfirm: async (pw) => {
                  await apiFetch(`/admin/users/${r.id}`, {
                    method: 'DELETE',
                    body: JSON.stringify({ admin_password: pw }),
                  });
                  qc.invalidateQueries({ queryKey: ['admin-users'] });
                  showToast('User deleted.', 'info');
                },
              })
            }
          >
            Delete
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-extrabold flex items-center gap-2">
            <ShieldCheck className="w-7 h-7 text-accent" /> System Admin Control Panel
          </h1>
          <p className="text-sm text-muted mt-1">
            Manage TPO accounts, user sessions, roll unlinking, security audit logs, and OTP policy settings.
          </p>
        </div>
        <Button
          variant="danger"
          onClick={() =>
            setStepUp({
              title: 'Force Logout Everyone',
              description: 'Enter your Admin password to revoke ALL active sessions across Students, TPOs, and Admins.',
              onConfirm: async (pw) => {
                await apiFetch('/admin/force-logout-all', {
                  method: 'POST',
                  body: JSON.stringify({ admin_password: pw }),
                });
                showToast('All platform sessions signed out.', 'warning');
              },
            })
          }
          icon={<LogOut className="w-4 h-4" />}
        >
          Force Logout Everyone
        </Button>
      </div>

      {/* Admin Panel Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'tpos' as const, label: 'TPO Accounts', icon: <UserPlus className="w-4 h-4" /> },
          { id: 'users' as const, label: 'Users & Students', icon: <Users className="w-4 h-4" /> },
          { id: 'alumni-videos' as const, label: 'Alumni Videos', icon: <Film className="w-4 h-4" /> },
          { id: 'audit' as const, label: 'Audit Logs & Email Status', icon: <MailCheck className="w-4 h-4" /> },
          { id: 'settings' as const, label: 'Security Settings', icon: <Settings className="w-4 h-4" /> },
        ].map((item) => (
          <Button
            key={item.id}
            variant={tab === item.id ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setTab(item.id)}
            icon={item.icon}
          >
            {item.label}
          </Button>
        ))}
      </div>

      {tab === 'tpos' && (
        <Card className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xl font-display font-extrabold">TPO Accounts (Invite-Only)</h2>
            <Button onClick={() => setAddOpen(true)} icon={<UserPlus className="w-4 h-4" />}>
              Add TPO
            </Button>
          </div>
          {tposLoading ? <Skeleton className="h-48 w-full" /> : <Table data={tpos} columns={tpoCols} keyExtractor={(r) => r.id} />}
        </Card>
      )}

      {tab === 'users' && (
        <Card className="flex flex-col gap-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Input label="Search Name, Gmail, or Roll No" value={userSearch} onChange={(e) => setUserSearch(e.target.value)} />
            <Select
              label="Filter by Role"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              options={[
                { value: '', label: 'All Roles' },
                { value: 'STUDENT', label: 'STUDENT' },
                { value: 'TPO', label: 'TPO' },
                { value: 'ADMIN', label: 'ADMIN' },
              ]}
            />
          </div>
          {usersLoading ? (
            <Skeleton className="h-56 w-full" />
          ) : (
            <Table data={usersData?.items || []} columns={userCols} keyExtractor={(r) => r.id} pageSize={15} />
          )}
        </Card>
      )}

      {tab === 'audit' && (
        <div className="flex flex-col gap-6">
          <Card className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="w-full sm:w-64">
                <Input label="Filter Audit Action" value={auditFilter} onChange={(e) => setAuditFilter(e.target.value)} placeholder="e.g. LOGIN_FAILED" />
              </div>
              <Button variant="secondary" onClick={exportAuditCsv} icon={<Download className="w-4 h-4" />}>
                Export Audit CSV
              </Button>
            </div>
            <Table
              data={auditLogs}
              keyExtractor={(r) => r.id}
              pageSize={10}
              columns={[
                { key: 'time', header: 'Time', render: (r) => <span className="text-xs">{new Date(r.created_at).toLocaleString()}</span> },
                { key: 'action', header: 'Action', render: (r) => <Badge variant="neutral">{r.action}</Badge> },
                { key: 'target', header: 'Target', render: (r) => <span className="text-xs font-mono">{r.target_type}:{r.target_id}</span> },
                { key: 'ip', header: 'IP', render: (r) => <span className="text-xs font-mono">{r.ip_address || '-'}</span> },
              ]}
            />
          </Card>

          <Card className="flex flex-col gap-3">
            <h2 className="text-lg font-display font-extrabold">Email &amp; OTP Delivery Status (Masked)</h2>
            <Table
              data={emailLogs}
              keyExtractor={(r) => r.id}
              pageSize={10}
              columns={[
                { key: 'to', header: 'Recipient (Masked)', render: (r) => <span className="text-xs font-mono">{r.to_email_masked}</span> },
                { key: 'subj', header: 'Subject', render: (r) => <span className="text-xs font-bold">{r.subject}</span> },
                { key: 'prov', header: 'Provider', render: (r) => <Badge variant="neutral">{r.provider}</Badge> },
                {
                  key: 'stat',
                  header: 'Status',
                  render: (r) => <Badge variant={r.delivery_status === 'sent' ? 'success' : 'danger'}>{r.delivery_status}</Badge>,
                },
                { key: 'att', header: 'Attempts', render: (r) => r.attempts },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'alumni-videos' && <AdminAlumniVideosPanel />}

      {tab === 'settings' && (
        <Card className="max-w-xl flex flex-col gap-4">
          <h2 className="text-xl font-display font-extrabold">OTP, Rate Limit &amp; Maintenance Settings</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="User OTP Expiry (minutes)"
              type="number"
              min={1}
              max={30}
              value={settingsForm.otp_expiry_minutes}
              onChange={(e) => setSettingsForm({ ...settingsForm, otp_expiry_minutes: Number(e.target.value) })}
            />
            <Input
              label="Admin OTP Expiry (minutes)"
              type="number"
              min={1}
              max={15}
              value={settingsForm.admin_otp_expiry_minutes}
              onChange={(e) => setSettingsForm({ ...settingsForm, admin_otp_expiry_minutes: Number(e.target.value) })}
            />
            <Input
              label="Max OTPs / Email / Hour"
              type="number"
              min={1}
              max={50}
              value={settingsForm.max_otps_per_email_per_hour}
              onChange={(e) => setSettingsForm({ ...settingsForm, max_otps_per_email_per_hour: Number(e.target.value) })}
            />
            <Input
              label="Max OTPs / IP / Day"
              type="number"
              min={5}
              max={200}
              value={settingsForm.max_otps_per_ip_per_day}
              onChange={(e) => setSettingsForm({ ...settingsForm, max_otps_per_ip_per_day: Number(e.target.value) })}
            />
          </div>
          <label className="flex items-center gap-2 text-sm font-display font-bold cursor-pointer">
            <input
              type="checkbox"
              checked={settingsForm.maintenance_mode}
              onChange={(e) => setSettingsForm({ ...settingsForm, maintenance_mode: e.target.checked })}
              className="w-4 h-4 accent-[#C8173F]"
            />
            <span>Enable Maintenance Mode (blocks non-Admin logins)</span>
          </label>
          <Button
            onClick={() =>
              setStepUp({
                title: 'Save Security Settings',
                description: 'Confirm your Admin password to apply platform security settings.',
                onConfirm: async (pw) => {
                  await apiFetch('/admin/settings', {
                    method: 'PUT',
                    body: JSON.stringify({ ...settingsForm, admin_password: pw }),
                  });
                  qc.invalidateQueries({ queryKey: ['admin-settings'] });
                  showToast('Security settings saved.', 'success');
                },
              })
            }
            className="w-fit"
          >
            Save Settings
          </Button>
        </Card>
      )}

      {/* Add TPO Modal */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Invite New TPO Account">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addTpoMut.mutate();
          }}
          className="flex flex-col gap-3"
        >
          <Input label="Full Name" value={tpoForm.name} onChange={(e) => setTpoForm({ ...tpoForm, name: e.target.value })} required />
          <Input
            label="Gmail Address"
            type="email"
            placeholder="officer@gmail.com"
            value={tpoForm.email}
            onChange={(e) => setTpoForm({ ...tpoForm, email: e.target.value })}
            required
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Designation"
              value={tpoForm.designation}
              onChange={(e) => setTpoForm({ ...tpoForm, designation: e.target.value })}
              required
            />
            <Input
              label="Department"
              value={tpoForm.department}
              onChange={(e) => setTpoForm({ ...tpoForm, department: e.target.value })}
              required
            />
          </div>
          <Input label="Phone" value={tpoForm.phone} onChange={(e) => setTpoForm({ ...tpoForm, phone: e.target.value })} />
          <Button type="submit" loading={addTpoMut.isPending} icon={<UserPlus className="w-4 h-4" />}>
            Create TPO &amp; Send 24h Invite
          </Button>
        </form>
      </Modal>

      {/* Step-Up Admin Password Modal */}
      <Modal open={Boolean(stepUp)} onClose={() => setStepUp(null)} title={stepUp?.title || 'Confirm Admin Password'}>
        <form onSubmit={runStepUp} className="flex flex-col gap-4">
          <div className="p-3 rounded-[12px] bg-[#FEF3C7] text-[#111111] nb-border text-xs font-bold flex items-start gap-2">
            <ShieldAlert className="w-4 h-4 text-accent shrink-0 mt-0.5" />
            <span>{stepUp?.description}</span>
          </div>
          <Input
            label="Enter Your Admin Password"
            type="password"
            value={stepUpPassword}
            onChange={(e) => setStepUpPassword(e.target.value)}
            required
          />
          <div className="flex items-center justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setStepUp(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" loading={stepUpLoading}>
              Confirm Action
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
