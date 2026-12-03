import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, UserPlus } from 'lucide-react';
import { Button, Card, Input, Select } from '../components/ui';
import { useAuth, UserRole } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

interface RegisterResponse {
  access_token: string;
  refresh_token: string;
  user: {
    id: number;
    name: string;
    email: string;
    role: UserRole;
    is_active: boolean;
  };
}

export const RegisterPage: React.FC = () => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rollNo, setRollNo] = useState('');
  const [branch, setBranch] = useState('CSE');
  const [batch, setBatch] = useState('2026');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { setSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);
    try {
      const data = await apiFetch<RegisterResponse>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          name,
          email,
          password,
          role: 'student',
          roll_no: rollNo,
          branch,
          batch: Number(batch),
        }),
      });
      setSession(data.user, data.access_token, data.refresh_token);
      showToast('Account created! Complete your profile to unlock AI predictions.', 'success');
      navigate('/student/profile');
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
            Create your PlaceIQ account to build your ATS resume, simulate placements, and apply to campus drives.
          </p>

          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            {errorMsg && (
              <div
                role="alert"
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
                label="Roll Number"
                value={rollNo}
                onChange={(e) => setRollNo(e.target.value)}
                placeholder="CS2026001"
                required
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

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Select
                label="Branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                options={[
                  { value: 'CSE', label: 'Computer Science (CSE)' },
                  { value: 'IT', label: 'Information Tech (IT)' },
                  { value: 'ECE', label: 'Electronics (ECE)' },
                  { value: 'EEE', label: 'Electrical (EEE)' },
                  { value: 'ME', label: 'Mechanical (ME)' },
                  { value: 'CE', label: 'Civil (CE)' },
                ]}
              />
              <Input
                label="Graduation Batch"
                type="number"
                value={batch}
                onChange={(e) => setBatch(e.target.value)}
                min={2024}
                max={2030}
                required
              />
            </div>

            <Input
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              helperText="Minimum 6 characters"
              minLength={6}
              required
            />

            <Button type="submit" loading={loading} icon={<UserPlus className="w-4 h-4" />}>
              Create Student Account
            </Button>

            <div className="text-center text-xs text-muted">
              Already registered?{' '}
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
