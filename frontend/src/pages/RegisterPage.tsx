import React, { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, ShieldCheck, UserPlus } from 'lucide-react';
import { Badge, Button, Card, Input, PasswordPolicyInput, Select, validatePasswordSubmission } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

function isValidEmailFormat(email: string): boolean {
  const clean = email.trim().toLowerCase();
  return /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/.test(clean);
}

function isValidGmail(email: string): boolean {
  const clean = email.trim().toLowerCase();
  return /^[a-z0-9._%+-]+@gmail\.com$/.test(clean);
}

export const RegisterPage: React.FC = () => {
  const [name, setName] = useState('');
  const [rollNo, setRollNo] = useState('');
  const [batch, setBatch] = useState('A');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{
    name?: string;
    rollNo?: string;
    batch?: string;
    email?: string;
  }>({});
  const alertRef = useRef<HTMLDivElement | null>(null);

  const { showToast } = useToast();
  const navigate = useNavigate();

  const reportError = (
    msg: string,
    fields: { name?: string; rollNo?: string; batch?: string; email?: string } = {}
  ) => {
    setFieldErrors(fields);
    setErrorMsg(msg);
    showToast(msg, 'error');
    requestAnimationFrame(() => {
      alertRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setFieldErrors({});

    const cleanName = name.trim().replace(/\s+/g, ' ');
    const cleanRoll = rollNo.trim();
    const cleanEmail = email.trim().toLowerCase();

    if (cleanName.length < 2) {
      reportError('Please enter your full name (at least 2 characters).', {
        name: 'Please enter your full name (at least 2 characters).',
      });
      return;
    }
    if (!cleanRoll) {
      reportError('Please enter your roll number.', { rollNo: 'Please enter your roll number.' });
      return;
    }
    if (!isValidEmailFormat(cleanEmail)) {
      const msg = 'Please enter a valid email address (for example: yourname@gmail.com).';
      reportError(msg, { email: msg });
      return;
    }
    if (!isValidGmail(cleanEmail)) {
      const msg = 'Only @gmail.com email addresses are allowed for registration.';
      reportError(msg, { email: msg });
      return;
    }
    const pwErr = validatePasswordSubmission(password, confirmPassword, {
      minLength: 8,
      maxLength: 64,
      userEmail: cleanEmail,
    });
    if (pwErr) {
      reportError(pwErr);
      return;
    }

    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/auth/student/register', {
        method: 'POST',
        body: JSON.stringify({
          name: cleanName,
          roll_no: cleanRoll,
          batch,
          email: cleanEmail,
          password,
          confirm_password: confirmPassword,
        }),
      });
      showToast(res.message || 'Account created! Please sign in.', 'success');
      navigate('/login');
    } catch (err) {
      const apiErr = err as { code?: string; message?: string };
      const msg =
        apiErr?.message || 'Registration failed. Please verify your details and try again.';
      const code = apiErr?.code || '';
      const nextFields: { rollNo?: string; batch?: string; email?: string } = {};
      if (code === 'ROLL_NOT_FOUND' || code === 'ROLL_ALREADY_CLAIMED' || code === 'STUDENT_INACTIVE') {
        nextFields.rollNo = msg;
      } else if (code === 'BATCH_MISMATCH' || code === 'INVALID_BATCH') {
        nextFields.batch = msg;
      } else if (
        code === 'EMAIL_ALREADY_REGISTERED' ||
        code === 'INVALID_EMAIL' ||
        code === 'EMAIL_DOMAIN_NOT_ALLOWED'
      ) {
        nextFields.email = msg;
      }
      reportError(msg, nextFields);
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
          <div className="flex items-center justify-between gap-2 mb-1">
            <h1 className="text-2xl font-display font-extrabold">Student Registration</h1>
            <Badge variant="highlight">MCA FY Roster</Badge>
          </div>
          <p className="text-sm text-muted mb-4">
            Claim your MCA FY roster record with your Gmail address, then sign in with 2-step OTP verification.
          </p>

          <div className="p-3 rounded-[12px] bg-surface-warm nb-border text-xs text-muted mb-4 flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 text-accent shrink-0 mt-0.5" />
            <span>
              <strong>Privacy Notice:</strong> Parents&apos; names are never stored or displayed. Only your verified Gmail &amp; display name are kept.
            </span>
          </div>

          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
            {errorMsg && (
              <div
                ref={alertRef}
                role="alert"
                aria-live="assertive"
                className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold"
              >
                {errorMsg}
              </div>
            )}

            <Input
              label="Full Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Amit Rai"
              error={fieldErrors.name}
              required
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Roll No"
                value={rollNo}
                onChange={(e) => setRollNo(e.target.value)}
                placeholder="e.g. 185"
                error={fieldErrors.rollNo}
                required
              />
              <Select
                label="Batch"
                value={batch}
                onChange={(e) => setBatch(e.target.value)}
                error={fieldErrors.batch}
                options={['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` }))}
              />
            </div>

            <Input
              label="Gmail Address"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="yourname@gmail.com"
              helperText="Only @gmail.com addresses are permitted"
              error={fieldErrors.email}
              required
            />

            <PasswordPolicyInput
              password={password}
              onPasswordChange={setPassword}
              confirmPassword={confirmPassword}
              onConfirmPasswordChange={setConfirmPassword}
              minLength={8}
              maxLength={64}
              userName={name}
              userEmail={email}
              userRollNo={rollNo}
            />

            {errorMsg && (
              <p className="text-xs font-bold text-[#991B1B] bg-[#FEE2E2] px-3 py-2 rounded-[10px] nb-border">
                {errorMsg}
              </p>
            )}

            <Button type="submit" loading={loading} icon={<UserPlus className="w-4 h-4" />}>
              Claim Account &amp; Continue
            </Button>

            <div className="text-center text-xs text-muted">
              Already claimed your account?{' '}
              <Link to="/login" className="font-display font-bold text-accent hover:underline">
                Sign in here
              </Link>
            </div>
          </form>
        </Card>
      </div>
    </div>
  );
};
