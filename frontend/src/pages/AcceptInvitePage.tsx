import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, GraduationCap, ShieldCheck } from 'lucide-react';
import { Badge, Button, Card, PasswordPolicyInput, evaluatePasswordPolicy } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

export const AcceptInvitePage: React.FC = () => {
  const [params] = useSearchParams();
  const token = params.get('token') || '';
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!token) {
      setErrorMsg('Invite token is missing from the link.');
      return;
    }
    const rules = evaluatePasswordPolicy(password, { minLength: 10 });
    const failed = rules.find((r) => !r.met);
    if (failed) {
      setErrorMsg(`Password rule failed: ${failed.label}`);
      return;
    }
    if (password !== confirmPassword) {
      setErrorMsg('Passwords do not match.');
      return;
    }

    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/accept-invite', {
        method: 'POST',
        body: JSON.stringify({ token, new_password: password }),
      });
      showToast(res.message, 'success');
      navigate('/login');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to accept invite.';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 text-ink">
      <div className="w-full max-w-lg flex flex-col gap-5">
        <Link to="/" className="flex items-center justify-center gap-2.5">
          <div className="w-11 h-11 rounded-[14px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center">
            <GraduationCap className="w-6 h-6" />
          </div>
          <span className="font-display font-extrabold text-2xl">PlaceIQ</span>
        </Link>

        <Card>
          <div className="flex items-center justify-between gap-2 mb-2">
            <h1 className="text-2xl font-display font-extrabold">Accept TPO Invitation</h1>
            <Badge variant="highlight">One-Time Setup</Badge>
          </div>
          <div className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs text-muted mb-4 flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 text-accent shrink-0 mt-0.5" />
            <span>
              Set your own strong password below. After activation, sign in using your Gmail, password, and a 6-digit login code.
            </span>
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            {errorMsg && (
              <div role="alert" aria-live="assertive" className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold">
                {errorMsg}
              </div>
            )}
            <PasswordPolicyInput
              password={password}
              onPasswordChange={setPassword}
              confirmPassword={confirmPassword}
              onConfirmPasswordChange={setConfirmPassword}
              minLength={10}
              label="Set Password"
            />
            <Button type="submit" loading={loading} icon={<CheckCircle2 className="w-4 h-4" />}>
              Activate Account
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
};
