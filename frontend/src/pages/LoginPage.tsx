import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, KeyRound, LogIn } from 'lucide-react';
import { Badge, Button, Card, Input, Modal } from '../components/ui';
import { useAuth, UserRole } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiFetch } from '../lib/api';

interface LoginResponse {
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

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotResult, setForgotResult] = useState<string | null>(null);

  const { setSession } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const routeForRole = (role: UserRole) =>
    role === 'admin' ? '/admin' : role === 'recruiter' ? '/recruiter' : '/student';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      showToast('Please enter email and password.', 'warning');
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch<LoginResponse>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      setSession(data.user, data.access_token, data.refresh_token);
      showToast(`Welcome back, ${data.user.name}!`, 'success');
      navigate(routeForRole(data.user.role));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Login failed';
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoFill = (demoEmail: string, demoPass: string) => {
    setEmail(demoEmail);
    setPassword(demoPass);
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email: forgotEmail }),
      });
      setForgotResult(res.message);
    } catch {
      setForgotResult('Mock email dispatched: check console/mail log for reset link.');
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
          <div className="flex items-center justify-between gap-2 mb-4">
            <h1 className="text-2xl font-display font-extrabold">Sign In</h1>
            <Badge variant="highlight">JWT Secured</Badge>
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <Input
              label="Campus / Work Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student1@placeiq.edu"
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
            <div className="flex items-center justify-between text-xs">
              <button
                type="button"
                onClick={() => setForgotOpen(true)}
                className="font-display font-bold text-accent hover:underline"
              >
                Forgot password?
              </button>
              <Link to="/register" className="font-display font-bold hover:underline">
                Create student account
              </Link>
            </div>
            <Button type="submit" loading={loading} icon={<LogIn className="w-4 h-4" />}>
              Sign In to Portal
            </Button>
          </form>

          <div className="mt-6 pt-4 border-t-2 border-ink">
            <p className="text-xs font-display font-bold uppercase tracking-wider text-muted mb-2.5">
              Quick Demo Logins (Seeded Accounts)
            </p>
            <div className="grid grid-cols-3 gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleDemoFill('student1@placeiq.edu', 'Student@123')}
              >
                Student
              </Button>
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
        </Card>
      </div>

      <Modal open={forgotOpen} onClose={() => setForgotOpen(false)} title="Reset Password (Mock Email)">
        <form onSubmit={handleForgotSubmit} className="flex flex-col gap-4">
          <p className="text-sm text-muted">
            Enter your registered email. In development mode, a mock password reset notification is logged server-side.
          </p>
          <Input
            label="Email Address"
            type="email"
            value={forgotEmail}
            onChange={(e) => setForgotEmail(e.target.value)}
            required
          />
          {forgotResult && (
            <div className="p-3 rounded-[12px] bg-highlight text-[#111111] nb-border text-xs font-bold">
              {forgotResult}
            </div>
          )}
          <Button type="submit" icon={<KeyRound className="w-4 h-4" />}>
            Send Reset Link
          </Button>
        </form>
      </Modal>
    </div>
  );
};
