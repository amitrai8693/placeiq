import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, KeyRound, Laptop, Moon, Sun, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button, Card, Input } from '../../components/ui';
import { useAccessibility } from '../../context/AccessibilityContext';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { apiFetch } from '../../lib/api';

export const SettingsPage: React.FC = () => {
  const { settings, toggleTheme, toggleHighContrast, toggleLargeText, toggleReduceMotion } =
    useAccessibility();
  const { user, clearSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const { data: trustedDevices = [] } = useQuery<
    Array<{ id: number; device_label: string; last_used_at: string; expires_at: string }>
  >({
    queryKey: ['trusted-devices'],
    queryFn: () => apiFetch('/auth/trusted-devices'),
  });

  const revokeDeviceMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/auth/trusted-devices/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['trusted-devices'] });
      showToast('Trusted device revoked.', 'info');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const pwMut = useMutation({
    mutationFn: () =>
      apiFetch('/common/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      }),
    onSuccess: () => {
      setCurrentPassword('');
      setNewPassword('');
      showToast('Password updated!', 'success');
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  });

  const exportJson = async () => {
    try {
      const data = await apiFetch('/common/export-data');
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `PlaceIQ_${user?.email || 'data'}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('Personal data exported as JSON!', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Export failed', 'error');
    }
  };

  const deleteAccount = async () => {
    if (!window.confirm('Permanently delete your account? This cannot be undone.')) return;
    try {
      await apiFetch('/common/delete-account', { method: 'DELETE' });
      clearSession();
      showToast('Account deleted.', 'info');
      navigate('/');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Delete failed', 'error');
    }
  };

  return (
    <div className="flex flex-col gap-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-display font-extrabold">Account & Accessibility Settings</h1>
        <p className="text-sm text-muted mt-1">Manage security, display accessibility, and personal data export.</p>
      </div>

      <Card>
        <h2 className="text-lg font-display font-extrabold mb-3">Theme & Accessibility</h2>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="secondary"
            onClick={toggleTheme}
            icon={settings.theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          >
            Theme: {settings.theme === 'dark' ? 'Dark' : 'Light'}
          </Button>
          <Button variant={settings.largeText ? 'highlight' : 'secondary'} onClick={toggleLargeText}>
            Large Text: {settings.largeText ? 'ON' : 'OFF'}
          </Button>
          <Button variant={settings.highContrast ? 'highlight' : 'secondary'} onClick={toggleHighContrast}>
            High Contrast: {settings.highContrast ? 'ON' : 'OFF'}
          </Button>
          <Button variant={settings.reduceMotion ? 'highlight' : 'secondary'} onClick={toggleReduceMotion}>
            Reduce Motion: {settings.reduceMotion ? 'ON' : 'OFF'}
          </Button>
        </div>
      </Card>

      <Card>
        <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
          <KeyRound className="w-5 h-5 text-accent" /> Change Password
        </h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            pwMut.mutate();
          }}
          className="flex flex-col gap-3 max-w-md"
        >
          <Input
            label="Current Password"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
          <Input
            label="New Password"
            type="password"
            minLength={8}
            helperText="Min 8 chars, uppercase, lowercase, and number"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
          <Button type="submit" loading={pwMut.isPending} className="w-fit">
            Update Password
          </Button>
        </form>
      </Card>

      {user?.role !== 'admin' && (
        <Card>
          <h2 className="text-lg font-display font-extrabold mb-3 flex items-center gap-2">
            <Laptop className="w-5 h-5 text-accent" /> Trusted Devices (30-Day OTP Skip)
          </h2>
          {trustedDevices.length === 0 ? (
            <p className="text-xs text-muted">No trusted devices registered on this account.</p>
          ) : (
            <div className="flex flex-col gap-2">
              {trustedDevices.map((d) => (
                <div
                  key={d.id}
                  className="p-3 rounded-[12px] bg-surface-warm nb-border flex items-center justify-between gap-2 text-xs"
                >
                  <div>
                    <div className="font-display font-bold">{d.device_label}</div>
                    <div className="text-muted">Expires {new Date(d.expires_at).toLocaleDateString()}</div>
                  </div>
                  <Button
                    size="sm"
                    variant="danger"
                    loading={revokeDeviceMut.isPending}
                    onClick={() => revokeDeviceMut.mutate(d.id)}
                  >
                    Revoke
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      <Card warm className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-display font-extrabold">Privacy & Data Control</h2>
          <p className="text-xs text-muted">Download a copy of your profile & portfolio in JSON format.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={exportJson} icon={<Download className="w-4 h-4" />}>
            Export Data (JSON)
          </Button>
          {user?.role !== 'admin' && (
            <Button variant="danger" onClick={deleteAccount} icon={<Trash2 className="w-4 h-4" />}>
              Delete Account
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
};
