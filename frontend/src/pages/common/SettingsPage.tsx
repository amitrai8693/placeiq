import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Download, KeyRound, Moon, Sun, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button, Card, Input, PasswordPolicyInput, validatePasswordSubmission } from '../../components/ui';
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

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [pwError, setPwError] = useState<string | null>(null);

  const pwMut = useMutation({
    mutationFn: () => {
      setPwError(null);
      if (!currentPassword) {
        throw new Error('Please enter your current password.');
      }
      const pwErr = validatePasswordSubmission(newPassword, confirmNewPassword, {
        minLength: 8,
        maxLength: 64,
        userEmail: user?.email || '',
      });
      if (pwErr) {
        throw new Error(pwErr);
      }
      return apiFetch('/common/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmNewPassword,
        }),
      });
    },
    onSuccess: () => {
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
      setPwError(null);
      showToast('Password updated!', 'success');
    },
    onError: (err: Error) => {
      setPwError(err.message);
      showToast(err.message, 'error');
    },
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
          noValidate
          className="flex flex-col gap-3 max-w-md"
        >
          {pwError && (
            <div role="alert" aria-live="assertive" className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold">
              {pwError}
            </div>
          )}
          <Input
            label="Current Password"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
          <PasswordPolicyInput
            password={newPassword}
            onPasswordChange={setNewPassword}
            confirmPassword={confirmNewPassword}
            onConfirmPasswordChange={setConfirmNewPassword}
            minLength={8}
            maxLength={64}
            userName={user?.name || ''}
            userEmail={user?.email || ''}
            label="New Password"
            confirmLabel="Confirm New Password"
          />
          <Button type="submit" loading={pwMut.isPending} className="w-fit">
            Update Password
          </Button>
        </form>
      </Card>

      <Card warm className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-display font-extrabold">Privacy & Data Control</h2>
          <p className="text-xs text-muted">Download a copy of your profile & portfolio in JSON format.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={exportJson} icon={<Download className="w-4 h-4" />}>
            Export Data (JSON)
          </Button>
          {user?.role !== 'ADMIN' && (
            <Button variant="danger" onClick={deleteAccount} icon={<Trash2 className="w-4 h-4" />}>
              Delete Account
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
};
