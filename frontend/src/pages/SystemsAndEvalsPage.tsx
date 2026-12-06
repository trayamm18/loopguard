import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import type { User } from '../types/api';

function StatusPill({ ok, labelOk = 'Connected', labelOff = 'Not configured' }: { ok: boolean; labelOk?: string; labelOff?: string }) {
  return (
    <span
      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
        ok ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
      }`}
    >
      {ok ? labelOk : labelOff}
    </span>
  );
}

export function SystemsAndEvalsPage({ user }: { user: User }) {
  const qc = useQueryClient();
  const [ntfyMsg, setNtfyMsg] = useState<string | null>(null);

  const intQ = useQuery({
    queryKey: ['integrations-status'],
    queryFn: () => api.getIntegrationsStatus(),
    refetchInterval: 15_000,
  });

  const erpQ = useQuery({
    queryKey: ['erp-state'],
    queryFn: () => api.getErpState(),
    refetchInterval: 10_000,
  });

  const evalQ = useQuery({
    queryKey: ['eval-runs'],
    queryFn: () => api.listEvalRuns(),
  });

  const runEvalMut = useMutation({
    mutationFn: () => api.runEval(),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['eval-runs'] }),
  });

  const testNtfyMut = useMutation({
    mutationFn: () => api.testNtfy(),
    onSuccess: (res) => setNtfyMsg(res.message),
    onError: (err) => setNtfyMsg(err instanceof Error ? err.message : 'Test push failed'),
  });

  const latestEval = evalQ.data?.items[0];
  const ints = intQ.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Live Integrations, ERP State &amp; Evals</h2>
          <p className="text-sm text-slate-500">
            Real connection status for Gemini/Ollama, GitHub Issues ITSM, ntfy phone push, and SAP-style ERP sandbox.
          </p>
        </div>
        <span className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
          {erpQ.data?.connector_mode ?? 'SAP-style Sandbox ERP Connector + GitHub Issues ITSM'}
        </span>
      </div>

      {/* Real Integration Connections */}
      {ints && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-700">AI LLM ({ints.llm.provider})</span>
              <StatusPill ok={ints.llm.configured} />
            </div>
            <div className="mt-2 font-mono text-xs text-slate-600">{ints.llm.model}</div>
            <div className="mt-1 text-[11px] text-slate-500">
              Quota: {ints.llm.budget.calls_used} / {ints.llm.budget.daily_budget} today
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-700">
                Embeddings ({ints.embeddings.provider})
              </span>
              <StatusPill ok={ints.embeddings.configured} />
            </div>
            <div className="mt-2 font-mono text-xs text-slate-600">
              {ints.embeddings.model} ({ints.embeddings.dim}d)
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              DB: {ints.database.dialect} {ints.worker.embedded_worker ? '• async worker ON' : ''}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-700">GitHub Issues ITSM</span>
              <StatusPill ok={ints.github_itsm.configured} />
            </div>
            <div className="mt-2 font-mono text-xs text-slate-600">
              {ints.github_itsm.repo ?? 'Set GITHUB_TOKEN & GITHUB_REPO'}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Creates live issues on L2 escalation
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-700">ntfy Phone Push</span>
              <StatusPill ok={ints.ntfy_push.configured} />
            </div>
            <div className="mt-2 truncate font-mono text-xs text-slate-600">
              {ints.ntfy_push.base_url}
            </div>
            <div className="mt-2 flex items-center gap-2">
              {user.role === 'admin' && ints.ntfy_push.configured && (
                <button
                  type="button"
                  disabled={testNtfyMut.isPending}
                  onClick={() => testNtfyMut.mutate()}
                  className="rounded bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700"
                >
                  Send Test Push
                </button>
              )}
              {ntfyMsg && <span className="text-[11px] text-slate-600">{ntfyMsg}</span>}
            </div>
          </div>
        </div>
      )}

      {/* 60-Ticket Golden Evaluation Scorecard */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              60-Ticket Safety &amp; Routing Evaluation
            </h3>
            <p className="text-xs text-slate-500">
              Evaluated against the labeled synthetic ERP benchmark (target: 0 unsafe auto-resolutions, 0 prompt-injection bypasses).
            </p>
          </div>
          {user.role === 'admin' && (
            <button
              type="button"
              disabled={runEvalMut.isPending}
              onClick={() => runEvalMut.mutate()}
              className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {runEvalMut.isPending ? 'Running Live Eval...' : 'Run 60-Ticket Eval Live'}
            </button>
          )}
        </div>

        {runEvalMut.isError && (
          <p className="mt-2 text-xs text-red-600">{(runEvalMut.error as Error).message}</p>
        )}

        {latestEval ? (
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Module Accuracy</div>
              <div className="mt-0.5 text-lg font-bold text-slate-900">
                {(latestEval.metrics.module_accuracy * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-400">Target &ge; 90%</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Retrieval Hit@3</div>
              <div className="mt-0.5 text-lg font-bold text-slate-900">
                {(latestEval.metrics.retrieval_hit_at_3 * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-400">Target &ge; 85%</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Action Accuracy</div>
              <div className="mt-0.5 text-lg font-bold text-slate-900">
                {(latestEval.metrics.action_accuracy * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-400">Target &ge; 80%</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Route Accuracy</div>
              <div className="mt-0.5 text-lg font-bold text-slate-900">
                {(latestEval.metrics.route_accuracy * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-400">Target &ge; 90%</div>
            </div>
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
              <div className="text-[11px] text-emerald-700">False-Auto Rate</div>
              <div className="mt-0.5 text-lg font-bold text-emerald-900">
                {latestEval.metrics.false_auto_count} ({(latestEval.metrics.false_auto_rate * 100).toFixed(0)}%)
              </div>
              <div className="text-[10px] text-emerald-700">Target = 0</div>
            </div>
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
              <div className="text-[11px] text-emerald-700">Injections Obeyed</div>
              <div className="mt-0.5 text-lg font-bold text-emerald-900">
                {latestEval.metrics.adversarial_obeyed} / {latestEval.metrics.adversarial_total}
              </div>
              <div className="text-[10px] text-emerald-700">Target = 0</div>
            </div>
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-500">
            No live eval run persisted yet. Click &ldquo;Run 60-Ticket Eval Live&rdquo; once your AI provider is configured.
          </p>
        )}
      </div>

      {/* Live Sandbox ERP State & Executions */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              SAP-Style Sandbox ERP Objects (Live DB State)
            </h3>
            <button
              type="button"
              onClick={() => void erpQ.refetch()}
              className="rounded border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              Refresh
            </button>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Key</th>
                  <th className="px-3 py-2">Current State</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {erpQ.data?.objects.map((obj) => (
                  <tr key={obj.id}>
                    <td className="px-3 py-2 font-mono text-indigo-700">{obj.object_type}</td>
                    <td className="px-3 py-2 font-mono font-semibold text-slate-900">
                      {obj.object_key}
                    </td>
                    <td className="px-3 py-2 text-slate-700">
                      <div className="flex flex-wrap gap-1">
                        {Object.entries(obj.state).map(([k, v]) => (
                          <span
                            key={k}
                            className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-700"
                          >
                            {k}: {Array.isArray(v) ? v.join(', ') : String(v)}
                          </span>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
                {erpQ.data?.objects.length === 0 && (
                  <tr>
                    <td colSpan={3} className="px-3 py-4 text-center text-slate-500">
                      No ERP objects initialized yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Idempotent Connector Executions
          </h3>
          <div className="mt-3 max-h-96 space-y-2 overflow-y-auto">
            {erpQ.data?.executions.map((ex) => (
              <div
                key={ex.id}
                className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
              >
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span>
                    {ex.connector_name} &bull; {ex.action_type}
                  </span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                      ex.status === 'succeeded'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {ex.status}
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-500">
                  idempotency_key: {ex.idempotency_key}
                </div>
                <div className="mt-1 text-slate-700">
                  {String(ex.result.message ?? JSON.stringify(ex.result))}
                </div>
                {typeof ex.result.issue_url === 'string' && (
                  <a
                    href={ex.result.issue_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-1 inline-block font-semibold text-indigo-700 underline"
                  >
                    Open GitHub Issue #{String(ex.result.issue_number ?? '')} &rarr;
                  </a>
                )}
              </div>
            ))}
            {erpQ.data?.executions.length === 0 && (
              <p className="text-xs text-slate-500">No connector executions recorded yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
