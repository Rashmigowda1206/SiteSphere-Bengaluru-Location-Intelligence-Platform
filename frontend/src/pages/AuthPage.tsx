import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MapPin, Lock, Mail, User } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { LOCATION_LABEL } from '../lib/api';

export function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [organization, setOrganization] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register({ email, full_name: fullName, password, organization, role: 'Analyst' });
      }
      navigate('/');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Authentication failed. Check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F9FC] flex items-center justify-center p-4">
      <div className="w-full max-w-md sitesphere-card p-8">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-[#3267DB] flex items-center justify-center">
            <MapPin className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="text-xl font-extrabold font-display text-[#17243A]">
              Site<span className="text-[#3267DB]">Sphere</span>
            </div>
            <div className="text-[11px] font-semibold text-[#37B99B] uppercase tracking-wider">{LOCATION_LABEL}</div>
          </div>
        </div>

        <h1 className="text-xl font-bold font-display text-[#17243A]">
          {mode === 'login' ? 'Sign in to SiteSphere' : 'Create Analyst Account'}
        </h1>
        <p className="text-xs text-[#78869B] mt-1 mb-5">
          Find the Right Location. Build the Next Successful Store.
        </p>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === 'register' && (
            <>
              <div className="relative">
                <User className="w-4 h-4 text-[#78869B] absolute left-3.5 top-3" />
                <input required type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full Name" className="w-full h-10 pl-10 pr-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-sm" />
              </div>
              <input type="text" value={organization} onChange={(e) => setOrganization(e.target.value)} placeholder="Organization (optional)" className="w-full h-10 px-3.5 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-sm" />
            </>
          )}
          <div className="relative">
            <Mail className="w-4 h-4 text-[#78869B] absolute left-3.5 top-3" />
            <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email Address" className="w-full h-10 pl-10 pr-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-sm" />
          </div>
          <div className="relative">
            <Lock className="w-4 h-4 text-[#78869B] absolute left-3.5 top-3" />
            <input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password (min 8 chars)" className="w-full h-10 pl-10 pr-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-sm" />
          </div>

          {error && <div className="p-2.5 rounded-lg bg-[#FDECEF] text-[#E65B6A] text-xs">{error}</div>}

          <button disabled={submitting} type="submit" className="w-full h-10 rounded-xl bg-[#3267DB] text-white text-sm font-semibold hover:bg-[#2755BD] disabled:opacity-60 transition">
            {submitting ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="mt-4 text-center text-xs text-[#78869B]">
          {mode === 'login' ? (
            <>Need an account? <button className="text-[#3267DB] font-semibold hover:underline" onClick={() => setMode('register')}>Register</button></>
          ) : (
            <>Already registered? <button className="text-[#3267DB] font-semibold hover:underline" onClick={() => setMode('login')}>Sign in</button></>
          )}
        </div>

        <div className="mt-6 p-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-[11px] text-[#526074] space-y-1">
          <div className="font-bold text-[#17243A]">Local Portfolio Accounts (Seeded):</div>
          <div>Admin: <code>admin@sitesphere.in</code> / <code>Admin@SiteSphere2026!</code></div>
          <div>Analyst: <code>analyst@sitesphere.in</code> / <code>Analyst@SiteSphere2026!</code></div>
          <div>Viewer: <code>viewer@sitesphere.in</code> / <code>Viewer@SiteSphere2026!</code></div>
        </div>
      </div>
    </div>
  );
}
