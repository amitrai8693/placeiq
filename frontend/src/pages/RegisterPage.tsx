import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, UserPlus } from 'lucide-react';
import { Button, Card, Input, Select } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

interface RegisterResponse {
  message: string;
  email: string;
}

export const RegisterPage: React.FC = () => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rollNo, setRollNo] = useState('');
  const [branch, setBranch] = useState('MCA');
  const [batchDivision, setBatchDivision] = useState('A');
  const [passoutYear, setPassoutYear] = useState('2028');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);
    try {
      await apiFetch<RegisterResponse>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim(),
          password,
          role: 'student',
          roll_no: rollNo.trim() || undefined,
          branch,
          batch_division: batchDivision,
          passout_year: Number(passoutYear),
        }),
      });
      showToast('Account created! Sign in to verify your email with a 6-digit login code.', 'success');
      navigate('/login');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Registration failed';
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
          <h1 className="text-2xl font-display font-extrabold mb-1">Student Registration</h1>
          <p className="text-sm text-muted mb-5">
            Create your PlaceIQ account instantly, then sign in with your 2-step email verification code.
          </p>

          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            {errorMsg && (
              <div
                role="alert"
                aria-live="assertive"
                className="p-3 rounded-[12px] bg-[#FEE2E2] text-[#7F1D1D] nb-border text-xs font-bold"
              >
                {errorMsg}
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Full Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Aarav Sharma"
                required
              />
              <Input
                label="Roll Number (Optional)"
                value={rollNo}
                onChange={(e) => setRollNo(e.target.value)}
                placeholder="CS2026001"
              />
            </div>

            <Input
              label="College Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="aarav@placeiq.edu"
              required
            />

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Select
                label="Program / Branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                options={[
                  { value: 'MCA', label: 'MCA' },
                  { value: 'CSE', label: 'CSE' },
                  { value: 'IT', label: 'IT' },
                  { value: 'ECE', label: 'ECE' },
                ]}
              />
              <Select
                label="Batch Division"
                value={batchDivision}
                onChange={(e) => setBatchDivision(e.target.value)}
                options={['A', 'B', 'C', 'D', 'E'].map((d) => ({ value: d, label: `Batch ${d}` }))}
              />
              <Input
                label="Passout Year"
                type="number"
                value={passoutYear}
                onChange={(e) => setPassoutYear(e.target.value)}
                min={2024}
                max={2032}
                required
              />
            </div>

            <Input
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              helperText="Minimum 8 characters with uppercase, lowercase, and a number"
              minLength={8}
              required
            />

            <Button type="submit" loading={loading} icon={<UserPlus className="w-4 h-4" />}>
              Create Student Account
            </Button>

            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
              <span>
                Already registered?{' '}
                <Link to="/login" className="font-display font-bold text-accent hover:underline">
                  Sign in here
                </Link>
              </span>
              <span>
                MCA FY roster?{' '}
                <Link to="/activate" className="font-display font-bold text-ink hover:underline">
                  Activate Roll No
                </Link>
              </span>
            </div>
          </form>
        </Card>
      </div>
    </div>
  );
};
