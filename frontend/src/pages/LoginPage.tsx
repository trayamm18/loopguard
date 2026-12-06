import { useState } from 'react';
import { api, setStoredToken } from '../api/client';
import type { User } from '../types/api';

interface Props {
  onSuccess: (user: User) => void;
}

export function LoginPage({ onSuccess }: Props) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setStoredToken(res.access_token);
      onSuccess(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid min-h-dvh grid-cols-1 bg-slate-950 lg:grid-cols-12">
      {/* Left Brand & Architecture Panel (solid slate-950, crisp 1px borders) */}
      <div className="hidden flex-col justify-between border-r border-slate-800 bg-slate-950 p-12 text-white lg:col-span-7 lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-xl bg-indigo-600 text-sm font-bold text-white">
            LG
          </div>
          <div>
            <div className="text-base font-semibold text-white">LoopGuard</div>
            <div className="text-xs text-slate-400">ERP Incident Resolution Platform</div>
          </div>
        </div>

        <div className="max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs font-medium text-slate-300">
            <span className="size-2 rounded-full bg-emerald-500" />
            Human-in-the-Loop Support Operations
          </div>

          <h1 className="text-balance text-4xl font-bold leading-tight text-white">
            Autonomous triage with deterministic governance.
          </h1>
          <p className="text-pretty text-sm leading-relaxed text-slate-400">
            Resolve L1 and L2 ERP incidents with hybrid runbook retrieval, pre-LLM PII redaction,
            policy-gated execution, and immutable audit traces.
          </p>

          {/* 5-Stage Governance Anchor */}
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
            <div className="text-[11px] font-semibold uppercase text-slate-400">
              Execution Pipeline
            </div>
            <div className="mt-3 grid grid-cols-5 gap-2 text-center text-[11px]">
              {['1. PII Mask', '2. AI Triage', '3. Hybrid RAG', '4. Policy Gate', '5. Execute'].map(
                (stage, idx) => (
                  <div
                    key={stage}
                    className={`rounded-md border px-2 py-2 font-mono ${
                      idx === 3
                        ? 'border-indigo-500/60 bg-indigo-950/60 text-indigo-200'
                        : 'border-slate-800 bg-slate-950 text-slate-300'
                    }`}
                  >
                    {stage}
                  </div>
                ),
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 text-xs">
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="font-semibold text-white">Code Decides, LLM Proposes</div>
              <p className="mt-1 text-pretty text-slate-400">
                Medium and high-risk actions require explicit web or mobile approval.
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="font-semibold text-white">Idempotent Connectors</div>
              <p className="mt-1 text-pretty text-slate-400">
                Every ERP and ITSM execution is keyed, audited, and replay-safe.
              </p>
            </div>
          </div>
        </div>

        <div className="text-xs text-slate-500">
          LoopGuard Operations Console &bull; SAP-style Sandbox Connector
        </div>
      </div>

      {/* Right Sign-In Column */}
      <div className="flex items-center justify-center bg-slate-50 px-6 py-12 lg:col-span-5">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <div className="mb-7">
            <div className="flex items-center gap-2 lg:hidden">
              <span className="inline-flex size-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
                LG
              </span>
              <span className="text-base font-bold text-slate-900">LoopGuard</span>
            </div>
            <h2 className="mt-2 text-balance text-2xl font-bold text-slate-900">
              Sign in to Console
            </h2>
            <p className="mt-1 text-pretty text-sm text-slate-500">
              Enter your operator credentials to access the incident queue.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-slate-700">
                Work Email
              </label>
              <input
                id="email"
                type="email"
                required
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@company.com"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-600/20"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-slate-700">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-600/20"
              />
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors duration-150 hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? 'Authenticating...' : 'Sign in'}
            </button>
          </form>

          <div className="mt-6 border-t border-slate-100 pt-4 text-xs text-slate-500">
            Role-based access control enabled (Reviewer / Administrator).
          </div>
        </div>
      </div>
    </div>
  );
}
