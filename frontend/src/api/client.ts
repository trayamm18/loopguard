import type {
  AuditLogItem,
  ConfigAuditItem,
  ErpStateResponse,
  EvalRunItem,
  IncidentDetail,
  IncidentSummary,
  InsightsResponse,
  IntegrationsStatusResponse,
  KBDocItem,
  LoginResponse,
  MetricsSummary,
  RuntimeSettingsResponse,
  User,
} from '../types/api';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000';
const TOKEN_KEY = 'loopguard_jwt';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    try {
      const data = (await resp.json()) as { detail?: string };
      if (data.detail) message = data.detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  return (await resp.json()) as T;
}

export const api = {
  login: (email: string, password: string) =>
    apiFetch<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  me: () => apiFetch<User>('/auth/me'),
  health: () =>
    apiFetch<{
      status: string;
      ai_paused: boolean;
      llm_provider: string;
      llm_configured?: boolean;
    }>('/health'),

  listIncidents: (params: { status?: string; module?: string; priority?: string }) => {
    const sp = new URLSearchParams();
    if (params.status) sp.set('status', params.status);
    if (params.module) sp.set('module', params.module);
    if (params.priority) sp.set('priority', params.priority);
    const qs = sp.toString();
    return apiFetch<{ items: IncidentSummary[]; total: number }>(
      `/incidents${qs ? `?${qs}` : ''}`,
    );
  },

  createIncident: (text: string, processSync = true) =>
    apiFetch<IncidentSummary>('/incidents', {
      method: 'POST',
      body: JSON.stringify({ text, source: 'web_form', process_sync: processSync }),
    }),

  getIncident: (id: number) => apiFetch<IncidentDetail>(`/incidents/${id}`),

  submitDecision: (
    id: number,
    payload: {
      decision: 'approved' | 'edited' | 'rejected';
      edited_steps?: string[];
      reason_tag?: string;
      comment?: string;
    },
  ) =>
    apiFetch<{ decision_id: number; incident_status: string }>(`/incidents/${id}/decision`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMetrics: () => apiFetch<MetricsSummary>('/metrics/summary'),
  getInsights: () => apiFetch<InsightsResponse>('/insights'),
  listKb: () => apiFetch<{ items: KBDocItem[] }>('/kb'),
  promoteKb: (id: number) => apiFetch<{ id: number; status: string }>(`/kb/${id}/promote`, { method: 'POST' }),
  reindexKb: () => apiFetch<{ reindexed: number }>('/kb/reindex', { method: 'POST' }),
  listAudit: (event?: string) =>
    apiFetch<{ items: AuditLogItem[] }>(`/audit${event ? `?event=${encodeURIComponent(event)}` : ''}`),
  getSettings: () => apiFetch<RuntimeSettingsResponse>('/settings'),
  updateSettings: (auto_threshold: number, min_sim: number) =>
    apiFetch<{ auto_threshold: number; min_sim: number }>('/settings', {
      method: 'PUT',
      body: JSON.stringify({ auto_threshold, min_sim }),
    }),
  listConfigAudits: () => apiFetch<{ items: ConfigAuditItem[] }>('/config-audit'),
  runConfigAudit: (name: string, baseline: Record<string, unknown>, snapshot: Record<string, unknown>) =>
    apiFetch<ConfigAuditItem>('/config-audit', {
      method: 'POST',
      body: JSON.stringify({ name, baseline, snapshot }),
    }),
  getErpState: () => apiFetch<ErpStateResponse>('/erp/state'),
  getIntegrationsStatus: () => apiFetch<IntegrationsStatusResponse>('/integrations/status'),
  testNtfy: () => apiFetch<{ ok: boolean; message: string }>('/integrations/ntfy/test', { method: 'POST' }),
  listEvalRuns: () => apiFetch<{ items: EvalRunItem[] }>('/eval/runs'),
  runEval: () =>
    apiFetch<{ eval_run_id: number; metrics: EvalRunItem['metrics'] }>('/eval/run', {
      method: 'POST',
    }),
};
