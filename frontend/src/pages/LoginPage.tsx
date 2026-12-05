import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  GraduationCap,
  KeyRound,
  LogIn,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { Badge, Button, Card, Input, Modal, OtpInput, PasswordPolicyInput, validatePasswordSubmission } from '../components/ui';
import { AuthUser, useAuth, UserRole } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { ApiError, apiFetch } from '../lib/api';

interface LoginStep1Response {
  requires_otp: boolean;
  otp_session_id?: string | null;
  masked_email?: string | null;
  expires_in_seconds?: number;
  cooldown_seconds?: number;
  access_token?: string | null;
  user?: AuthUser | null;
}

interface VerifyOtpResponse {
  access_token: string;
  user: AuthUser;
}

function isValidGmail(email: string): boolean {
  return /^[a-z0-9._%+-]+@gmail\.com$/.test(email.trim().toLowerCase());
}

function formatCountdown(seconds: number): string {
  const s = Math.max(0, seconds);
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export const LoginPage: React.FC = () => {
  const [roleTab, setRoleTab] = useState<UserRole>('STUDENT');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);

  // Step 2 OTP state
  const [step, setStep] = useState<'credentials' | 'otp'>('credentials');
  const [otpSessionId, setOtpSessionId] = useState('');
  const [maskedEmail, setMaskedEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [expirySeconds, setExpirySeconds] = useState(300);
  const [resendCooldown, setResendCooldown] = useState(60);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [otpHasError, setOtpHasError] = useState(false);

  // Forgot Password modal
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotStep, setForgotStep] = useState<'email' | 'reset'>('email');
  const [forgotEmail, setForgotEmail] = useState('');
  const [resetOtp, setResetOtp] = useState('');
  const [resetPassword, setResetPassword] = useState('');
  const [resetConfirm, setResetConfirm] = useState('');
  const [forgotStatus, setForgotStatus] = useState<string | null>(null);
  const [forgotLoading, setForgotLoading] = useState(false);

  const { setSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const routeForRole = (role: UserRole) =>
    role === 'ADMIN' ? '/admin-panel' : role === 'TPO' ? '/tpo' : '/dashboard';

  useEffect(() => {
    if (step !== 'otp') return;
    const timer = window.setInterval(() => {
      setExpirySeconds((prev) => (prev > 0 ? prev - 1 : 0));
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [step]);

  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setOtpHasError(false);

    if (!isValidGmail(email)) {
      setErrorMsg('Please enter a valid @gmail.com address.');
      return;
    }
    if (!password) {
      setErrorMsg('Please enter your password.');
      return;
    }

    setLoading(true);
    try {
      const data = await apiFetch<LoginStep1Response>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          password,
          role: roleTab,
        }),
      });

      if (!data.requires_otp && data.access_token && data.user) {
        setSession(data.user, data.access_token);
        showToast(`Welcome, ${data.user.name}!`, 'success');
        navigate(routeForRole(data.user.role));
        return;
      }

      setOtpSessionId(data.otp_session_id || '');
      setMaskedEmail(data.masked_email || '');
      setOtp('');
      setExpirySeconds(data.expires_in_seconds ?? (roleTab === 'ADMIN' ? 180 : 300));
      setResendCooldown(data.cooldown_seconds ?? 60);
      setStep('otp');
      showToast(`6-digit login code emailed to ${data.masked_email || 'your Gmail'}.`, 'info');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Invalid email or password';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setOtpHasError(false);
    if (expirySeconds <= 0) {
      setOtpHasError(true);
      setErrorMsg('Your verification code has expired. Click Resend code or go back.');
      return;
    }
    if (otp.replace(/\D/g, '').length !== 6) {
      setOtpHasError(true);
      setErrorMsg('Please enter all 6 digits of your login code.');
      return;
    }

    setLoading(true);
    try {
      const data = await apiFetch<VerifyOtpResponse>('/auth/login/verify-otp', {
        method: 'POST',
        body: JSON.stringify({
          otp_session_id: otpSessionId,
          otp,
        }),
      });
      setSession(data.user, data.access_token);
      showToast(`Welcome back, ${data.user.name}!`, 'success');
      navigate(routeForRole(data.user.role));
    } catch (err) {
      setOtpHasError(true);
      if (err instanceof ApiError) {
        const details = (err.details || {}) as { remaining_attempts?: number; locked?: boolean; expired?: boolean };
        if (details.locked || err.status === 423) {
          setErrorMsg(
            err.code === 'ACCOUNT_LOCKED'
              ? err.message
              : 'Maximum wrong attempts reached. This code is locked.'
          );
        } else if (details.expired) {
          setErrorMsg('Verification code expired. Click Resend code to continue.');
        } else if (typeof details.remaining_attempts === 'number') {
          setErrorMsg(
            `Invalid or expired code (${details.remaining_attempts} attempt${
              details.remaining_attempts === 1 ? '' : 's'
            } remaining).`
          );
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg('Invalid or expired code.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (resendCooldown > 0 || !otpSessionId) return;
    setErrorMsg(null);
    setOtpHasError(false);
    setLoading(true);
    try {
      const res = await apiFetch<{
        message: string;
        otp_session_id?: string;
        expires_in_seconds?: number;
        cooldown_seconds?: number;
      }>('/auth/resend-otp', {
        method: 'POST',
        body: JSON.stringify({ otp_session_id: otpSessionId }),
      });
      if (res.otp_session_id) setOtpSessionId(res.otp_session_id);
      setOtp('');
      setExpirySeconds(res.expires_in_seconds ?? (roleTab === 'ADMIN' ? 180 : 300));
      setResendCooldown(res.cooldown_seconds ?? 60);
      showToast('A fresh 6-digit login code has been sent.', 'info');
    } catch (err) {
      if (err instanceof ApiError) {
        const details = (err.details || {}) as { retry_after?: number };
        if (typeof details.retry_after === 'number') {
          setResendCooldown(details.retry_after);
        }
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Unable to resend code right now.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleForgotEmailSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotStatus(null);
    if (!isValidGmail(forgotEmail)) {
      setForgotStatus('Please enter a valid @gmail.com address.');
      return;
    }
    setForgotLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email: forgotEmail.trim().toLowerCase() }),
      });
      setForgotStatus(res.message);
      setForgotStep('reset');
    } catch (err) {
      setForgotStatus(err instanceof Error ? err.message : 'Unable to process request.');
    } finally {
      setForgotLoading(false);
    }
  };

  const handleResetPasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotStatus(null);
    const pwErr = validatePasswordSubmission(resetPassword, resetConfirm, {
      minLength: 8,
      maxLength: 64,
      userEmail: forgotEmail,
    });
    if (pwErr) {
      setForgotStatus(pwErr);
      return;
    }
    setForgotLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          email: forgotEmail.trim().toLowerCase(),
          otp: resetOtp,
          new_password: resetPassword,
          confirm_password: resetConfirm,
        }),
      });
      showToast(res.message, 'success');
      setForgotOpen(false);
      setForgotStep('email');
      setResetOtp('');
      setResetPassword('');
      setResetConfirm('');
      setForgotStatus(null);
    } catch (err) {
      setForgotStatus(err instanceof Error ? err.message : 'Invalid or expired code.');
    } finally {
      setForgotLoading(false);
    }
  };

  const tabs: Array<{ id: UserRole; label: string }> = [
    { id: 'STUDENT', label: 'Student' },
    { id: 'TPO', label: 'TPO' },
    { id: 'ADMIN', label: 'Admin' },
  ];

  return (
    <div className="min-h-screen flex items-center justify-center p-4 text-ink">
      <div className="w-full max-w-md flex flex-col gap-5">
        <Link to="/" className="flex items-center justify-center gap-2.5">
          <div className="w-11 h-11 rounded-[14px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center">
            <GraduationCap className="w-6 h-6" />
          </div>
          <span className="font-display font-extrabold text-2xl">PlaceIQ</span>
        </Link>

        <Card>
          {step === 'credentials' ? (
            <>
              <div className="flex items-center justify-between gap-2 mb-4">
                <h1 className="text-2xl font-display font-extrabold">Sign In</h1>
                <Badge variant="highlight">Gmail + OTP</Badge>
              </div>

              {/* Three Role Tabs: Student | TPO | Admin */}
              <div
                role="tablist"
                aria-label="Account role tabs"
                className="grid grid-cols-3 gap-2 p-1.5 rounded-[14px] bg-surface-warm nb-border mb-4"
              >
                {tabs.map((t) => {
                  const active = roleTab === t.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => {
                        setRoleTab(t.id);
                        setErrorMsg(null);
                      }}
                      className={`py-2 px-3 rounded-[10px] font-display font-extrabold text-xs transition-all ${
                        active
                          ? 'bg-highlight text-[#111111] nb-border nb-shadow-sm'
                          : 'text-muted hover:text-ink'
                      }`}
                    >
                      {t.label}
                    </button>
                  );
                })}
              </div>

              <form onSubmit={handleCredentialsSubmit} className="flex flex-col gap-4">
                {errorMsg && (
                  <div
                    role="alert"
                    aria-live="assertive"
                    className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold"
                  >
                    {errorMsg}
                  </div>
                )}

                <Input
                  label="Gmail Address"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="yourname@gmail.com"
                  required
                />

                <div className="flex flex-col gap-1.5 w-full">
                  <label htmlFor="login-password" className="font-display font-bold text-sm text-ink">
                    Password
                  </label>
                  <div className="relative">
                    <input
                      id="login-password"
                      type={showPw ? 'text' : 'password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      required
                      className="min-h-[44px] w-full rounded-[14px] bg-surface pl-3.5 pr-11 py-2 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPw((s) => !s)}
                      aria-label={showPw ? 'Hide password' : 'Show password'}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted hover:text-ink"
                    >
                      {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <button
                    type="button"
                    onClick={() => {
                      setForgotOpen(true);
                      setForgotStep('email');
                      setForgotStatus(null);
                    }}
                    className="font-display font-bold text-accent hover:underline"
                  >
                    Forgot password?
                  </button>
                  {roleTab === 'STUDENT' && (
                    <Link to="/register" className="font-display font-bold text-ink hover:underline">
                      Student Roster Sign Up
                    </Link>
                  )}
                </div>

                <Button type="submit" loading={loading} icon={<LogIn className="w-4 h-4" />}>
                  Continue to Verification
                </Button>
              </form>
            </>
          ) : (
            <form onSubmit={handleVerifyOtp} className="flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <h1 className="text-2xl font-display font-extrabold">Enter login code</h1>
                <Badge variant="highlight">{roleTab} 2FA</Badge>
              </div>

              <div className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-accent shrink-0 mt-0.5" />
                <span>
                  We emailed a 6-digit login code to <strong>{maskedEmail}</strong>. Enter it below to access your{' '}
                  <strong>{roleTab}</strong> portal.
                </span>
              </div>

              {errorMsg && (
                <div
                  role="alert"
                  aria-live="assertive"
                  className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold"
                >
                  {errorMsg}
                </div>
              )}

              <OtpInput
                value={otp}
                onChange={(val) => {
                  setOtp(val);
                  if (otpHasError) setOtpHasError(false);
                }}
                disabled={loading}
                error={otpHasError}
              />

              <div className="flex items-center justify-between text-xs font-display font-bold">
                <span className={`inline-flex items-center gap-1 ${expirySeconds <= 30 ? 'text-danger' : 'text-muted'}`}>
                  <Clock className="w-3.5 h-3.5" />
                  {expirySeconds > 0 ? `Expires in ${formatCountdown(expirySeconds)}` : 'Code expired'}
                </span>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={resendCooldown > 0 || loading}
                  onClick={handleResendOtp}
                  icon={<RefreshCw className="w-3.5 h-3.5" />}
                >
                  {resendCooldown > 0 ? `Resend code (${resendCooldown}s)` : 'Resend code'}
                </Button>
              </div>

              <Button
                type="submit"
                loading={loading}
                disabled={expirySeconds <= 0}
                icon={<CheckCircle2 className="w-4 h-4" />}
              >
                Verify &amp; Sign In
              </Button>

              <button
                type="button"
                onClick={() => {
                  setStep('credentials');
                  setOtp('');
                  setErrorMsg(null);
                  setOtpHasError(false);
                }}
                className="inline-flex items-center justify-center gap-1.5 text-xs font-display font-bold text-muted hover:text-ink"
              >
                <ArrowLeft className="w-3.5 h-3.5" /> Back to login
              </button>
            </form>
          )}
        </Card>
      </div>

      <Modal
        open={forgotOpen}
        onClose={() => setForgotOpen(false)}
        title={forgotStep === 'email' ? 'Reset Your Password' : 'Enter Reset Code & New Password'}
      >
        {forgotStep === 'email' ? (
          <form onSubmit={handleForgotEmailSubmit} className="flex flex-col gap-4">
            <p className="text-sm text-muted">
              Enter your registered Gmail address to receive a 6-digit password reset code.
            </p>
            <Input
              label="Gmail Address"
              type="email"
              value={forgotEmail}
              onChange={(e) => setForgotEmail(e.target.value)}
              placeholder="yourname@gmail.com"
              required
            />
            {forgotStatus && (
              <div role="alert" aria-live="polite" className="p-3 rounded-[12px] bg-highlight text-[#111111] nb-border text-xs font-bold">
                {forgotStatus}
              </div>
            )}
            <Button type="submit" loading={forgotLoading} icon={<KeyRound className="w-4 h-4" />}>
              Send Reset Code
            </Button>
          </form>
        ) : (
          <form onSubmit={handleResetPasswordSubmit} noValidate className="flex flex-col gap-4">
            {forgotStatus && (
              <div role="alert" aria-live="polite" className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs font-bold">
                {forgotStatus}
              </div>
            )}
            <OtpInput value={resetOtp} onChange={setResetOtp} idPrefix="reset-otp" />
            <PasswordPolicyInput
              password={resetPassword}
              onPasswordChange={setResetPassword}
              confirmPassword={resetConfirm}
              onConfirmPasswordChange={setResetConfirm}
              minLength={8}
              maxLength={64}
              userEmail={forgotEmail}
              label="New Password"
            />
            <div className="flex items-center justify-between gap-2">
              <Button type="button" size="sm" variant="ghost" onClick={() => setForgotStep('email')}>
                Back
              </Button>
              <Button type="submit" loading={forgotLoading} icon={<CheckCircle2 className="w-4 h-4" />}>
                Reset Password
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
