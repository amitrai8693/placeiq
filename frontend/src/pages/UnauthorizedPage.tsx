import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { Button, Card } from '../components/ui';
import { useAuth } from '../context/AuthContext';

export const UnauthorizedPage: React.FC = () => {
  const { user } = useAuth();
  const home =
    user?.role === 'admin'
      ? '/admin'
      : user?.role === 'recruiter'
      ? '/recruiter'
      : user?.role === 'student'
      ? '/student'
      : '/login';

  return (
    <div className="min-h-screen flex items-center justify-center p-4 text-ink">
      <Card className="max-w-md w-full text-center flex flex-col items-center gap-4">
        <div className="w-14 h-14 rounded-[16px] bg-accent text-white nb-border nb-shadow-sm flex items-center justify-center">
          <ShieldAlert className="w-7 h-7" />
        </div>
        <div className="text-xs font-display font-extrabold uppercase tracking-wider px-3 py-1 rounded-pill bg-highlight text-[#111111] nb-border">
          HTTP 403 · Access Denied
        </div>
        <h1 className="text-2xl font-display font-extrabold">Role Restricted Area</h1>
        <p className="text-sm text-muted">
          Your current account role ({user?.role || 'guest'}) does not have permission to view this portal.
        </p>
        <Link to={home}>
          <Button variant="primary">Return to My Dashboard</Button>
        </Link>
      </Card>
    </div>
  );
};
