import { useEffect, useState } from 'react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { api, getStoredToken, setStoredToken } from './api/client';
import { AuditLogPage } from './pages/AuditLogPage';
import { ConfigAuditPage } from './pages/ConfigAuditPage';
import { InboxPage } from './pages/InboxPage';
import { IncidentDetailPage } from './pages/IncidentDetailPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { LoginPage } from './pages/LoginPage';
import { MetricsPage } from './pages/MetricsPage';
import { ProductInsightsPage } from './pages/ProductInsightsPage';
import { SettingsPage } from './pages/SettingsPage';
import { SystemsAndEvalsPage } from './pages/SystemsAndEvalsPage';
import type { User } from './types/api';

type Tab = 'inbox' | 'systems' | 'metrics' | 'kb' | 'insights' | 'audit' | 'config_audit' | 'settings';

const NAV_GROUPS: Array<{
  heading: string;
  items: Array<{ id: Tab; label: string; adminOnly?: boolean }>;
}> = [
  {
    heading: 'Operations',
    items: [
      { id: 'inbox', label: 'Inbox' },
      { id: 'systems', label: 'Systems & Evals' },
    ],
  },
  {
    heading: 'Intelligence',
    items: [
      { id: 'metrics', label: 'Metrics' },
      { id: 'insights', label: 'Product Insights' },
      { id: 'kb', label: 'Knowledge Base' },
    ],
  },
  {
    heading: 'Governance',
    items: [
      { id: 'audit', label: 'Audit Log' },
      { id: 'config_audit', label: 'Config Audit' },
      { id: 'settings', label: 'Settings', adminOnly: true },
    ],
  },
];

const TAB_TITLES: Record<Tab, string> = {
  inbox: 'Incident Queue',
  systems: 'Systems, ERP State & Safety Evals',
  metrics: 'Adoption & Operations Metrics',
  kb: 'Runbook Knowledge Base',
  insights: 'Product & Escalation Insights',
  audit: 'Immutable Audit Log',
  config_audit: 'Configuration Drift Audit',
  settings: 'Policy & Runtime Settings',
};

export function DashboardShell({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [tab, setTab] = useState<Tab>('inbox');
  const [selectedIncidentId, setSelectedIncidentId] = useState<number | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const healthQ = useQuery({
    queryKey: ['health'],
    queryFn: () => api.health(),
    refetchInterval: 30_000,
  });

  const inboxCountQ = useQuery({
    queryKey: ['incidents', 'awaiting_approval', '', ''],
    queryFn: () => api.listIncidents({ status: 'awaiting_approval' }),
    refetchInterval: 15_000,
  });
  const pendingCount = inboxCountQ.data?.total ?? 0;

  function selectTab(next: Tab) {
    setTab(next);
    if (next !== 'inbox') setSelectedIncidentId(null);
    setMobileNavOpen(false);
  }

  return (
    <div className="flex min-h-dvh bg-slate-50 text-slate-900">
      {/* Desktop Left Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-slate-800 bg-slate-950 text-slate-200 lg:flex">
        <div>
          <div className="flex h-14 items-center gap-3 border-b border-slate-800 px-5">
            <span className="inline-flex size-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
              LG
            </span>
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-white">LoopGuard</div>
              <div className="text-[11px] text-slate-400">ERP Incident Ops</div>
            </div>
          </div>

          <nav aria-label="Primary" className="space-y-6 px-3 py-5">
            {NAV_GROUPS.map((group) => {
              const visibleItems = group.items.filter(
                (item) => !item.adminOnly || user.role === 'admin',
              );
              if (visibleItems.length === 0) return null;
              return (
                <div key={group.heading}>
                  <div className="px-3 text-[11px] font-semibold uppercase text-slate-500">
                    {group.heading}
                  </div>
                  <div className="mt-1.5 space-y-0.5">
                    {visibleItems.map((item) => {
                      const active = tab === item.id;
                      return (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => selectTab(item.id)}
                          className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors duration-150 ${
                            active
                              ? 'bg-indigo-600 text-white'
                              : 'text-slate-300 hover:bg-slate-900 hover:text-white'
                          }`}
                        >
                          <span className="truncate">{item.label}</span>
                          {item.id === 'inbox' && pendingCount > 0 && (
                            <span
                              className={`ml-2 rounded-full px-2 py-0.5 font-mono text-[11px] tabular-nums ${
                                active
                                  ? 'bg-indigo-500 text-white'
                                  : 'bg-amber-500/20 text-amber-300'
                              }`}
                            >
                              {pendingCount}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800 p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-white">{user.email}</div>
              <div className="mt-0.5 font-mono text-[11px] uppercase text-slate-400">
                {user.role}
              </div>
            </div>
            <button
              type="button"
              onClick={onLogout}
              className="shrink-0 rounded-md border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-800 hover:text-white"
            >
              Sign out
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-b border-slate-200 bg-white">
          <div className="flex h-14 items-center justify-between px-4 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                aria-label="Toggle navigation menu"
                onClick={() => setMobileNavOpen((v) => !v)}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 lg:hidden"
              >
                Menu
              </button>
              <h1 className="text-balance text-sm font-semibold text-slate-900 sm:text-base">
                {tab === 'inbox' && selectedIncidentId !== null
                  ? `Incident #${selectedIncidentId}`
                  : TAB_TITLES[tab]}
              </h1>
            </div>

            <div className="flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700">
                <span
                  className={`size-2 rounded-full ${
                    healthQ.data?.llm_configured === false
                      ? 'bg-rose-500'
                      : healthQ.data?.ai_paused
                        ? 'bg-amber-500'
                        : 'bg-emerald-500'
                  }`}
                />
                {healthQ.data?.llm_provider ? `AI: ${healthQ.data.llm_provider}` : 'AI Ready'}
              </span>
              <button
                type="button"
                onClick={onLogout}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 lg:hidden"
              >
                Sign out
              </button>
            </div>
          </div>

          {mobileNavOpen && (
            <nav aria-label="Mobile" className="border-t border-slate-200 bg-slate-950 p-3 lg:hidden">
              <div className="flex flex-wrap gap-1.5">
                {NAV_GROUPS.flatMap((g) => g.items)
                  .filter((item) => !item.adminOnly || user.role === 'admin')
                  .map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => selectTab(item.id)}
                      className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                        tab === item.id
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-900 text-slate-300'
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
              </div>
            </nav>
          )}

          {healthQ.data?.ai_paused && (
            <div className="border-t border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs font-semibold text-amber-900">
              AI paused: Daily LLM call budget exhausted. New incidents remain safely queued.
            </div>
          )}
          {healthQ.data && healthQ.data.llm_configured === false && (
            <div className="border-t border-rose-200 bg-rose-50 px-4 py-2 text-center text-xs font-semibold text-rose-900">
              AI Triage Offline: Configure LLM provider credentials on the server to process incoming tickets.
            </div>
          )}
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
          {tab === 'inbox' &&
            (selectedIncidentId !== null ? (
              <IncidentDetailPage
                incidentId={selectedIncidentId}
                onBack={() => setSelectedIncidentId(null)}
              />
            ) : (
              <InboxPage onSelectIncident={(id) => setSelectedIncidentId(id)} />
            ))}
          {tab === 'systems' && <SystemsAndEvalsPage user={user} />}
          {tab === 'metrics' && <MetricsPage />}
          {tab === 'kb' && <KnowledgeBasePage user={user} />}
          {tab === 'insights' && <ProductInsightsPage />}
          {tab === 'audit' && <AuditLogPage />}
          {tab === 'config_audit' && <ConfigAuditPage />}
          {tab === 'settings' && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1 } },
});

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(() => Boolean(getStoredToken()));

  useEffect(() => {
    const tok = getStoredToken();
    if (!tok) {
      setChecking(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setChecking(false));
  }, []);

  if (checking) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-slate-50 text-sm text-slate-500">
        Restoring session...
      </div>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      {user ? (
        <DashboardShell
          user={user}
          onLogout={() => {
            setStoredToken(null);
            setUser(null);
          }}
        />
      ) : (
        <LoginPage onSuccess={(u) => setUser(u)} />
      )}
    </QueryClientProvider>
  );
}

export default App;
