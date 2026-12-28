import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../lib/api';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  organization?: string;
  role: string;
  last_login_at?: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: { email: string; full_name: string; password: string; organization?: string; role?: string }) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() => {
    const raw = localStorage.getItem('sitesphere_user');
    return raw ? JSON.parse(raw) : null;
  });
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('sitesphere_token'));
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    api
      .get('/auth/me')
      .then((res) => {
        setUser(res.data);
        localStorage.setItem('sitesphere_user', JSON.stringify(res.data));
      })
      .catch(() => {
        setToken(null);
        setUser(null);
        localStorage.removeItem('sitesphere_token');
        localStorage.removeItem('sitesphere_user');
      })
      .finally(() => setLoading(false));
  }, [token]);

  const login = async (email: string, password: string) => {
    const res = await api.post('/auth/login', { email, password });
    localStorage.setItem('sitesphere_token', res.data.access_token);
    localStorage.setItem('sitesphere_user', JSON.stringify(res.data.user));
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const register = async (payload: { email: string; full_name: string; password: string; organization?: string; role?: string }) => {
    const res = await api.post('/auth/register', payload);
    localStorage.setItem('sitesphere_token', res.data.access_token);
    localStorage.setItem('sitesphere_user', JSON.stringify(res.data.user));
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore network error on logout
    }
    localStorage.removeItem('sitesphere_token');
    localStorage.removeItem('sitesphere_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
