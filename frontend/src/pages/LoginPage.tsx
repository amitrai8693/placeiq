import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Clock, GraduationCap, KeyRound, LogIn, RefreshCw, ShieldCheck } from 'lucide-react';
import { Badge, Button, Card, Input, Modal, OtpInput } from '../components/ui';
import { useAuth, UserRole } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { ApiError, apiFetch } from '../lib/api';

interface UserDto {
  id: number;
  name: string;
  email: string | null;
  role: UserRole;
  is_active: boolean;
  is_email_verified?: boolean;
}

interface LoginStep1Response {
  requires_otp: boolean;
  otp_session_id?: string | null;
  masked_email?: string | null;
  expires_in_seconds?: number;
  cooldown_seconds?: number;
  access_token?: string | null;
  user?: UserDto | null;
}

interface VerifyOtpResponse {
  access_token: string;
  user: UserDto;
}

function formatCountdown(seconds: number): string {
  const s = Math.max(0, seconds);
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export const LoginPage: React.FC = () => {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [trustDevice, setTrustDevice] = useState(false);

  // Step 2 OTP state
  const [step, setStep] = useState<'credentials' | 'otp'>('credentials');
  const [otpSessionId, setOtpSessionId] = useState<string>('');
  const [maskedEmail, setMaskedEmail] = useState<string>('');
  const [otp, setOtp] = useState('');
  const [expirySeconds, setExpirySeconds] = useState(300);
  const [resendCooldown, setResendCooldown] = useState(60);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [otpHasError, setOtpHasError] = useState(false);

  // Forgot Password modal state
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotStep, setForgotStep] = useState<'email' | 'reset'>('email');
  const [forgotEmail, setForgotEmail] = useState('');
  const [resetOtp, setResetOtp] = useState('');
  const [resetPassword, setResetPassword] = useState('');
  const [forgotStatus, setForgotStatus] = useState<string | null>(null);
  const [forgotLoading, setForgotLoading] = useState(false);

  const { setSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const routeForRole = (role: UserRole) =>
    role === 'admin' ? '/admin' : role === 'recruiter' ? '/recruiter' : '/dashboard';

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
    const trimmed = identifier.trim();
    if (!trimmed || !password) {
      setErrorMsg('Please enter your email and password.');
      return;
    }
    setLoading(true);
    try {
      const body = trimmed.includes('@')
        ? { email: trimmed, password, trust_device: trustDevice }
        : { roll_no: trimmed, password, trust_device: trustDevice };
      const data = await apiFetch<LoginStep1Response>('/auth/login', {
        method: 'POST',
        body: JSON.stringify(body),
      });

      if (!data.requires_otp && data.access_token && data.user) {
        setSession(data.user, data.access_token);
        showToast(`Welcome back, ${data.user.name}!`, 'success');
        navigate(routeForRole(data.user.role));
        return;
      }

      setOtpSessionId(data.otp_session_id || '');
      setMaskedEmail(data.masked_email || '');
      setOtp('');
      setExpirySeconds(data.expires_in_seconds ?? 300);
      setResendCooldown(data.cooldown_seconds ?? 60);
      setStep('otp');
      showToast(`Login code sent to ${data.masked_email || 'your email'}.`, 'info');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Sign-in failed';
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
      setErrorMsg('Your code has expired. Click Resend code to receive a new one.');
      return;
    }
    if (otp.replace(/\D/g, '').length !== 6) {
      setOtpHasError(true);
      setErrorMsg('Enter all 6 digits of your login code.');
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch<VerifyOtpResponse>('/auth/login/verify-otp', {
        method: 'POST',
        body: JSON.stringify({
          otp_session_id: otpSessionId,
          otp,
          trust_device: trustDevice,
        }),
      });
      setSession(data.user, data.access_token);
      showToast(`Welcome, ${data.user.name}!`, 'success');
      navigate(routeForRole(data.user.role));
    } catch (err) {
      setOtpHasError(true);
      if (err instanceof ApiError) {
        const details = (err.details || {}) as { remaining_attempts?: number; locked?: boolean; expired?: boolean };
        if (details.locked || err.status === 423) {
          setErrorMsg(
            err.code === 'ACCOUNT_LOCKED'
              ? err.message
              : 'Too many incorrect attempts. This code is now locked — please resend or go back to login.'
          );
        } else if (details.expired) {
          setErrorMsg('Your verification code has expired. Click Resend code to request a fresh code.');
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
      const res = await apiFetch<{ message: string; otp_session_id?: string; cooldown_seconds?: number }>(
        '/auth/resend-otp',
        {
          method: 'POST',
          body: JSON.stringify({ otp_session_id: otpSessionId }),
        }
      );
      if (res.otp_session_id) {
        setOtpSessionId(res.otp_session_id);
      }
      setOtp('');
      setExpirySeconds(300);
      setResendCooldown(res.cooldown_seconds ?? 60);
      showToast('A fresh 6-digit login code has been emailed to you.', 'info');
    } catch (err) {
      if (err instanceof ApiError) {
        const details = (err.details || {}) as { retry_after?: number };
        if (typeof details.retry_after === 'number') {
          setResendCooldown(details.retry_after);
        }
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Could not resend code right now.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleDemoFill = (demoEmail: string, demoPass: string) => {
    setIdentifier(demoEmail);
    setPassword(demoPass);
    setStep('credentials');
    setErrorMsg(null);
  };

  const handleForgotEmailSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotStatus(null);
    setForgotLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email: forgotEmail.trim() }),
      });
      setForgotStatus(res.message);
      setForgotStep('reset');
    } catch (err) {
      setForgotStatus(err instanceof Error ? err.message : 'Unable to send reset code.');
    } finally {
      setForgotLoading(false);
    }
  };

  const handleResetPasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotStatus(null);
    setForgotLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          email: forgotEmail.trim(),
          otp: resetOtp,
          new_password: resetPassword,
        }),
      });
      showToast(res.message, 'success');
      setForgotOpen(false);
      setForgotStep('email');
      setResetOtp('');
      setResetPassword('');
      setForgotStatus(null);
    } catch (err) {
      setForgotStatus(err instanceof Error ? err.message : 'Invalid or expired code.');
    } finally {
      setForgotLoading(false);
    }
  };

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
                <Badge variant="highlight">2-Step Email OTP</Badge>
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
                  label="Email Address"
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="you@college.edu or Roll No"
                  required
                />
                <Input
                  label="Password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                />

                <label className="flex items-center gap-2 text-xs text-muted cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={trustDevice}
                    onChange={(e) => setTrustDevice(e.target.checked)}
                    className="w-4 h-4 accent-[#C8173F]"
                  />
                  <span>Trust this device for 30 days (ignored for TPO/Admin)</span>
                </label>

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
                  <Link to="/activate" className="font-display font-bold text-ink hover:underline">
                    Activate MCA FY Roll No
                  </Link>
                  <Link to="/register" className="font-display font-bold hover:underline">
                    Register
                  </Link>
                </div>

                <Button type="submit" loading={loading} icon={<LogIn className="w-4 h-4" />}>
                  Continue to Verification
                </Button>
              </form>

              <div className="mt-6 pt-4 border-t-2 border-ink">
                <p className="text-xs font-display font-bold uppercase tracking-wider text-muted mb-2.5">
                  Quick Staff / Demo Logins
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleDemoFill('tpo@placeiq.edu', 'Admin@123')}
                  >
                    TPO Admin
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleDemoFill('recruiter1@techcorp.com', 'Recruiter@123')}
                  >
                    Recruiter
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <form onSubmit={handleVerifyOtp} className="flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <h1 className="text-2xl font-display font-extrabold">Enter login code</h1>
                <Badge variant="highlight">Step 2 of 2</Badge>
              </div>

              <div className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-accent shrink-0 mt-0.5" />
                <span>
                  We sent a 6-digit login code to <strong>{maskedEmail || 'your registered email'}</strong>. Enter it below to complete sign-in.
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
        title={forgotStep === 'email' ? 'Reset Your Password' : 'Enter Password Reset Code'}
      >
        {forgotStep === 'email' ? (
          <form onSubmit={handleForgotEmailSubmit} className="flex flex-col gap-4">
            <p className="text-sm text-muted">
              Enter your registered email address and we will send a 6-digit password reset code.
            </p>
            <Input
              label="Email Address"
              type="email"
              value={forgotEmail}
              onChange={(e) => setForgotEmail(e.target.value)}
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
          <form onSubmit={handleResetPasswordSubmit} className="flex flex-col gap-4">
            {forgotStatus && (
              <div role="alert" aria-live="polite" className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs font-bold">
                {forgotStatus}
              </div>
            )}
            <OtpInput value={resetOtp} onChange={setResetOtp} idPrefix="reset-otp" />
            <Input
              label="New Password"
              type="password"
              minLength={8}
              value={resetPassword}
              onChange={(e) => setResetPassword(e.target.value)}
              helperText="Min 8 chars, 1 uppercase, 1 lowercase, 1 number"
              required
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
