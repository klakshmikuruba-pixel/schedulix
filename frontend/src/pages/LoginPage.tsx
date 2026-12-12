import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Lock, LogIn, Shield, Users } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { extractApiError } from '../services/api';
import { useToast } from '../contexts/ToastContext';
import type { UserRole } from '../types';

export function LoginPage({ role }: { role: UserRole }): React.ReactElement {
  const { user, login } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isAdmin = role === 'admin';
  const targetPath = isAdmin ? '/admin/dashboard' : '/faculty/dashboard';

  useEffect(() => {
    if (user && user.role === role) {
      navigate(targetPath, { replace: true });
    }
  }, [user, role, targetPath, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password, role);
      notify('success', 'Signed in', `Welcome to the ${isAdmin ? 'Administrator' : 'Faculty'} Portal.`);
      navigate(targetPath, { replace: true });
    } catch (err) {
      const msg = extractApiError(err).message;
      setErrorMsg(msg);
      notify('error', 'Sign-in failed', msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="sx-app min-h-screen flex flex-col">
      <header className="sticky top-0 z-20 bg-[#070b1e]/80 backdrop-blur-xl border-b border-indigo-400/20">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-indigo-600/30 ring-1 ring-white/25">
              S
            </div>
            <span className="text-base font-extrabold tracking-wider text-white">SCHEDULIX</span>
          </Link>
          <Link
            to="/get-started"
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/25 bg-white/5 hover:bg-white/10 px-3.5 py-1.5 text-sm font-medium text-slate-200 hover:text-white transition-colors"
          >
            <ArrowLeft className="w-4 h-4 text-cyan-300" />
            Role Selection
          </Link>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md sx-glass rounded-3xl p-6 sm:p-8 space-y-6">
          <div className="space-y-2.5 text-center">
            <div
              className={`mx-auto h-12 w-12 rounded-2xl border flex items-center justify-center shadow-lg ${
                isAdmin
                  ? 'bg-gradient-to-br from-blue-500/25 to-violet-500/25 border-indigo-400/35 text-indigo-300'
                  : 'bg-gradient-to-br from-emerald-500/25 to-cyan-500/20 border-emerald-400/35 text-emerald-300'
              }`}
            >
              {isAdmin ? <Shield className="w-6 h-6" /> : <Users className="w-6 h-6" />}
            </div>
            <h1 className="text-2xl font-extrabold text-white">
              {isAdmin ? 'Administrator Login' : 'Faculty Portal Login'}
            </h1>
            <p className="text-sm text-slate-300">
              {isAdmin
                ? 'Sign in with your administrator credentials to manage institutional scheduling.'
                : 'Sign in with your faculty email and password to view your schedule and submit requests.'}
            </p>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="rounded-xl border border-rose-400/40 bg-rose-500/15 px-4 py-3 text-xs font-medium text-rose-200"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-sm font-medium text-slate-200 mb-1.5">
                Email Address
              </label>
              <input
                id="login-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder={isAdmin ? 'admin@institution.edu' : 'faculty@institution.edu'}
                className="w-full rounded-xl border border-indigo-400/30 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-sm font-medium text-slate-200 mb-1.5"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="login-password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-indigo-400/30 pl-10 pr-3.5 py-2.5 text-sm"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className={`w-full inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white shadow-lg disabled:opacity-60 transition-all ${
                isAdmin
                  ? 'sx-gradient-btn'
                  : 'bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500'
              }`}
            >
              <LogIn className="w-4 h-4" />
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="pt-3 border-t border-indigo-400/15 text-center text-xs text-slate-400">
            {isAdmin ? (
              <span>
                Need faculty access?{' '}
                <Link to="/faculty/login" className="text-cyan-300 font-medium hover:underline">
                  Go to Faculty Login
                </Link>
              </span>
            ) : (
              <span>
                Administrator?{' '}
                <Link to="/admin/login" className="text-cyan-300 font-medium hover:underline">
                  Go to Administrator Login
                </Link>
              </span>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
