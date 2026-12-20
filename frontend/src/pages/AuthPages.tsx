import React, { useState } from 'react';
import { Shield, Lock, Mail, User, Building2, AlertCircle, ArrowRight } from 'lucide-react';
import { AuthUser, extractErrorMessage, qsApi } from '../services/quantumshieldApi';

interface AuthPageProps {
  mode: 'login' | 'register';
  onSwitchMode: (mode: 'login' | 'register') => void;
  onAuthenticated: (token: string, user: AuthUser) => void;
}

export const AuthPages: React.FC<AuthPageProps> = ({ mode, onSwitchMode, onAuthenticated }) => {
  const [usernameOrEmail, setUsernameOrEmail] = useState('');
  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [fullName, setFullName] = useState('');
  const [organization, setOrganization] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === 'login') {
        const res = await qsApi.login(usernameOrEmail, password);
        onAuthenticated(res.access_token, res.user);
      } else {
        const res = await qsApi.register({ email, username, full_name: fullName, organization, password });
        onAuthenticated(res.access_token, res.user);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (u: string, p: string) => {
    setUsernameOrEmail(u);
    setPassword(p);
  };

  return (
    <div className="min-h-screen bg-[#060B14] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#0B1120] p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-11 w-11 rounded-xl bg-gradient-to-tr from-cyan-600 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
            <Shield className="h-6 w-6 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white tracking-wide">QuantumShield</h1>
            <p className="text-xs text-cyan-400">PKI Security & Post-Quantum Migration Platform</p>
          </div>
        </div>

        <h2 className="text-base font-semibold text-white mb-1">
          {mode === 'login' ? 'Sign in to your account' : 'Create a QuantumShield account'}
        </h2>
        <p className="text-xs text-slate-400 mb-5">
          {mode === 'login'
            ? 'Access PKI artifact analysis, risk assessments, and migration roadmaps.'
            : 'Register as a Standard User to upload certificates and generate PDF reports.'}
        </p>

        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'login' ? (
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Username or Email</label>
              <div className="relative">
                <User className="h-4 w-4 text-slate-500 absolute left-3 top-2.5" />
                <input
                  type="text"
                  required
                  value={usernameOrEmail}
                  onChange={(e) => setUsernameOrEmail(e.target.value)}
                  placeholder="admin@quantumshield.local"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900/80 pl-9 pr-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                />
              </div>
            </div>
          ) : (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Dr. Jane Doe"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">Username</label>
                  <input
                    type="text"
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="jdoe"
                    className="w-full rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">Organization</label>
                  <div className="relative">
                    <Building2 className="h-3.5 w-3.5 text-slate-500 absolute left-2.5 top-3" />
                    <input
                      type="text"
                      value={organization}
                      onChange={(e) => setOrganization(e.target.value)}
                      placeholder="University Lab"
                      className="w-full rounded-lg border border-slate-700 bg-slate-900/80 pl-8 pr-2 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                    />
                  </div>
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Email</label>
                <div className="relative">
                  <Mail className="h-4 w-4 text-slate-500 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="jdoe@university.edu"
                    className="w-full rounded-lg border border-slate-700 bg-slate-900/80 pl-9 pr-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-lg border border-slate-700 bg-slate-900/80 pl-9 pr-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 py-2.5 text-sm font-semibold text-white hover:from-cyan-400 hover:to-blue-500 disabled:opacity-50 transition-all"
          >
            {loading ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        {mode === 'login' && (
          <div className="mt-5 pt-4 border-t border-slate-800">
            <p className="text-[11px] text-slate-400 mb-2">Local Dev Seeded Accounts (Quick Fill):</p>
            <div className="grid grid-cols-3 gap-2">
              <button type="button" onClick={() => fillDemo('admin@quantumshield.local', 'Admin@QuantumShield1')} className="rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-[11px] text-cyan-300 hover:border-cyan-500/50">
                Admin
              </button>
              <button type="button" onClick={() => fillDemo('researcher@quantumshield.local', 'Researcher@QuantumShield1')} className="rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-[11px] text-emerald-300 hover:border-emerald-500/50">
                Researcher
              </button>
              <button type="button" onClick={() => fillDemo('user@quantumshield.local', 'User@QuantumShield1')} className="rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-[11px] text-slate-300 hover:border-slate-500">
                Standard
              </button>
            </div>
          </div>
        )}

        <div className="mt-5 text-center text-xs text-slate-400">
          {mode === 'login' ? (
            <>
              Need an account?{' '}
              <button type="button" onClick={() => onSwitchMode('register')} className="text-cyan-400 hover:underline font-medium">
                Register here
              </button>
            </>
          ) : (
            <>
              Already have an account?{' '}
              <button type="button" onClick={() => onSwitchMode('login')} className="text-cyan-400 hover:underline font-medium">
                Sign in
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
