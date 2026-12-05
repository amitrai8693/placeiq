import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, GraduationCap, KeyRound, Lock, ShieldCheck, UserCheck } from 'lucide-react';
import { Badge, Button, Card, Input, OtpInput, Select } from '../components/ui';
import { useAuth, UserRole } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

interface LookupResponse {
  roll_no: string;
  program: string;
  year: string;
  batch_division: string;
  academic_year: string;
  semester: number;
  has_email_on_file: boolean;
  has_phone_on_file: boolean;
  masked_email: string | null;
  masked_phone: string | null;
  available_methods: string[];
}

interface SendOtpResponse {
  otp_session_id?: string;
  challenge_id?: number;
  method: string;
  target_masked: string;
  message: string;
}

interface AuthResponse {
  access_token: string;
  user: { id: number; name: string; email: string | null; role: UserRole; is_active: boolean };
}

export const ActivatePage: React.FC = () => {
  const [rollNo, setRollNo] = useState('');
  const [lookup, setLookup] = useState<LookupResponse | null>(null);
  const [method, setMethod] = useState<'email_otp' | 'phone_otp' | 'tpo_approval'>('email_otp');
  const [collegeEmail, setCollegeEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [otpSessionId, setOtpSessionId] = useState<string | null>(null);
  const [challengeId, setChallengeId] = useState<number | null>(null);
  const [otpCode, setOtpCode] = useState('');
  const [approvalCode, setApprovalCode] = useState('');
  const [approvalSubmitted, setApprovalSubmitted] = useState(false);
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { setSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);
    try {
      const res = await apiFetch<LookupResponse>('/activate/lookup', {
        method: 'POST',
        body: JSON.stringify({ roll_no: rollNo.trim() }),
      });
      setLookup(res);
      const preferred = (res.available_methods[0] as 'email_otp' | 'phone_otp' | 'tpo_approval') || 'email_otp';
      setMethod(preferred);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to verify roll number.';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleSendOtp = async () => {
    if (!lookup) return;
    setErrorMsg(null);
    setLoading(true);
    try {
      const res = await apiFetch<SendOtpResponse>('/activate/send-otp', {
        method: 'POST',
        body: JSON.stringify({
          roll_no: lookup.roll_no,
          method,
          college_email: collegeEmail.trim() || undefined,
        }),
      });
      setOtpSessionId(res.otp_session_id || null);
      setChallengeId(res.challenge_id ?? null);
      showToast(res.message, 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to send OTP.';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleRequestApproval = async () => {
    if (!lookup) return;
    setErrorMsg(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/activate/request-approval', {
        method: 'POST',
        body: JSON.stringify({
          roll_no: lookup.roll_no,
          email: collegeEmail.trim(),
          phone: phone.trim(),
        }),
      });
      setApprovalSubmitted(true);
      showToast(res.message, 'info');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to submit TPO approval request.';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lookup) return;
    setErrorMsg(null);
    setLoading(true);
    try {
      const res = await apiFetch<AuthResponse>('/activate/complete', {
        method: 'POST',
        body: JSON.stringify({
          roll_no: lookup.roll_no,
          password,
          email: collegeEmail.trim() || undefined,
          phone: phone.trim() || undefined,
          otp_session_id: method !== 'tpo_approval' ? otpSessionId || undefined : undefined,
          otp: method !== 'tpo_approval' ? otpCode.trim() || undefined : undefined,
          challenge_id: method !== 'tpo_approval' ? challengeId || undefined : undefined,
          otp_code: method !== 'tpo_approval' ? otpCode.trim() || undefined : undefined,
          approval_code: method === 'tpo_approval' ? approvalCode.trim() : undefined,
        }),
      });
      setSession(res.user, res.access_token);
      showToast('Account activated! Welcome to PlaceIQ.', 'success');
      navigate('/student/profile');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Activation failed.';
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
            <h1 className="text-2xl font-display font-extrabold">Activate MCA FY Account</h1>
            <Badge variant="highlight">2-Factor Verified</Badge>
          </div>

          <div className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs text-muted mb-4 flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 text-accent shrink-0 mt-0.5" />
            <span>
              <strong>Privacy Notice:</strong> Parents&apos; names from college sheets are never stored or shown. Only your first name &amp; surname display name is kept (editable after login), and activation requires OTP or TPO verification.
            </span>
          </div>

          {errorMsg && (
            <div role="alert" className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold mb-4">
              {errorMsg}
            </div>
          )}

          {!lookup ? (
            <form onSubmit={handleLookup} className="flex flex-col gap-4">
              <Input
                label="Enter Your Roll Number"
                value={rollNo}
                onChange={(e) => setRollNo(e.target.value)}
                placeholder="e.g. 185"
                required
              />
              <Button type="submit" loading={loading} icon={<UserCheck className="w-4 h-4" />}>
                Verify Roll Number &amp; Batch
              </Button>
              <div className="text-center text-xs text-muted">
                Already activated?{' '}
                <Link to="/login" className="font-display font-bold text-accent hover:underline">
                  Sign in here
                </Link>
              </div>
            </form>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="p-3.5 rounded-card bg-highlight text-[#111111] nb-border flex items-center justify-between gap-2">
                <div className="font-display font-extrabold text-sm">
                  {lookup.program} {lookup.year} — Batch {lookup.batch_division} — Roll {lookup.roll_no}
                </div>
                <Badge variant="neutral">AY {lookup.academic_year}</Badge>
              </div>

              <Select
                label="Second-Factor Verification Method"
                value={method}
                onChange={(e) => {
                  setMethod(e.target.value as 'email_otp' | 'phone_otp' | 'tpo_approval');
                  setOtpSessionId(null);
                  setChallengeId(null);
                }}
                options={[
                  {
                    value: 'email_otp',
                    label: lookup.masked_email
                      ? `College Email OTP (${lookup.masked_email})`
                      : 'College Email OTP',
                  },
                  ...(lookup.has_phone_on_file
                    ? [{ value: 'phone_otp', label: `Phone OTP (${lookup.masked_phone})` }]
                    : []),
                  { value: 'tpo_approval', label: 'TPO Manual Approval Queue' },
                ]}
              />

              <form onSubmit={handleComplete} className="flex flex-col gap-3">
                <Input
                  label="College / Contact Email"
                  type="email"
                  value={collegeEmail}
                  onChange={(e) => setCollegeEmail(e.target.value)}
                  placeholder="your.name@college.edu"
                  required={method === 'tpo_approval' || !lookup.has_email_on_file}
                />

                <Input
                  label="Phone Number"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 98XXXXXXXX"
                  required={method === 'tpo_approval'}
                />

                {method !== 'tpo_approval' ? (
                  <div className="p-3.5 rounded-card bg-surface-warm nb-border flex flex-col gap-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold">Step 2: Request &amp; Enter 6-Digit OTP</span>
                      <Button type="button" size="sm" variant="secondary" onClick={handleSendOtp} loading={loading}>
                        {otpSessionId || challengeId ? 'Resend OTP' : 'Send OTP'}
                      </Button>
                    </div>
                    <OtpInput value={otpCode} onChange={setOtpCode} idPrefix="activate-otp" />
                  </div>
                ) : (
                  <div className="p-3.5 rounded-card bg-surface-warm nb-border flex flex-col gap-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold">TPO Manual Verification Queue</span>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={handleRequestApproval}
                        disabled={!collegeEmail || !phone}
                      >
                        {approvalSubmitted ? 'Requested' : 'Request Approval'}
                      </Button>
                    </div>
                    <Input
                      label="Enter TPO Approval Code (once approved)"
                      value={approvalCode}
                      onChange={(e) => setApprovalCode(e.target.value)}
                      placeholder="6-digit code from TPO"
                      required
                    />
                  </div>
                )}

                <Input
                  label="Set Your Password"
                  type="password"
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  helperText="Minimum 8 chars with uppercase, lowercase, and number"
                  placeholder="Minimum 8 characters"
                  required
                />

                <div className="flex items-center justify-between gap-2 pt-1">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setLookup(null);
                      setOtpSessionId(null);
                      setChallengeId(null);
                      setErrorMsg(null);
                    }}
                  >
                    Change Roll No
                  </Button>
                  <Button
                    type="submit"
                    loading={loading}
                    icon={method === 'tpo_approval' ? <KeyRound className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                  >
                    Activate &amp; Sign In
                  </Button>
                </div>
              </form>
            </div>
          )}

          <div className="mt-4 pt-3 border-t border-ink/15 text-[11px] text-muted flex items-center gap-1.5">
            <Lock className="w-3.5 h-3.5 shrink-0" />
            <span>Protected by rate limiting (5 attempts / 15 min per IP &amp; roll number).</span>
          </div>
        </Card>
      </div>
    </div>
  );
};
