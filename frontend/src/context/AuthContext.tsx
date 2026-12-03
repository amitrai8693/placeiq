import React, { createContext, useContext, useEffect, useState } from 'react';

export type UserRole = 'student' | 'admin' | 'recruiter';

export interface AuthUser {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  loading: boolean;
  setSession: (user: AuthUser, accessToken: string, refreshToken: string) => void;
  clearSession: () => void;
  updateUser: (user: AuthUser) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    try {
      const savedUser = localStorage.getItem('placeiq_user');
      const savedToken = localStorage.getItem('placeiq_access_token');
      if (savedUser && savedToken) {
        setUser(JSON.parse(savedUser));
        setAccessToken(savedToken);
      }
    } catch {
      // ignore invalid storage
    } finally {
      setLoading(false);
    }
  }, []);

  const setSession = (u: AuthUser, token: string, refresh: string) => {
    setUser(u);
    setAccessToken(token);
    localStorage.setItem('placeiq_user', JSON.stringify(u));
    localStorage.setItem('placeiq_access_token', token);
    localStorage.setItem('placeiq_refresh_token', refresh);
  };

  const clearSession = () => {
    setUser(null);
    setAccessToken(null);
    localStorage.removeItem('placeiq_user');
    localStorage.removeItem('placeiq_access_token');
    localStorage.removeItem('placeiq_refresh_token');
  };

  const updateUser = (u: AuthUser) => {
    setUser(u);
    localStorage.setItem('placeiq_user', JSON.stringify(u));
  };

  return (
    <AuthContext.Provider value={{ user, accessToken, loading, setSession, clearSession, updateUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
