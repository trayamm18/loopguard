import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import { RiskBadge, RouteBadge, StatusBadge } from '../components/Badges';
import { extractErpTerms } from '../utils/erpGlossary';

interface Props {
  incidentId: number;
  onBack: () => void;
}

const REASON_TAGS = [
  { value: 'wrong_runbook', label: 'Wrong runbook' },
  { value: 'missing_step', label: 'Missing step' },
  { value: 'unsafe', label: 'Unsafe' },
  { value: 'needs_more_info', label: 'Needs more info' },
  { value: 'other', label: 'Other' },
];

export function IncidentDetailPage({ incidentId, onBack }: Props) {
  const qc = useQueryClient();
  const [selectedCitationId, setSelectedCitationId] = useState<number | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [rejectMode, setRejectMode] = useState(false);
  const [editedStepsText, setEditedStepsText] = useState('');
  const [reasonTag, setReasonTag] = useState('missing_step');
  const [comment, setComment] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ['incident', incidentId],
    queryFn: () => api.getIncident(incidentId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === 'new' || st === 'triaged' || st === 'proposed' ? 2_000 : false;
    },
  });

  const latest = data?.proposals[data.proposals.length - 1];
  const canDecide = data?.status === 'awaiting_approval' && latest;

  useEffect(() => {
    if (latest) {
      setEditedStepsText(latest.steps.join('\n'));
      if (latest.citations.length > 0 && selectedCitationId === null) {
        setSelectedCitationId(latest.citations[0].id);
      }
    }
  }, [latest, selectedCitationId]);

  const decisionMut = useMutation({
    mutationFn: (payload: {
      decision: 'approved' | 'edited' | 'rejected';
      edited_steps?: string[];
      reason_tag?: string;
      comment?: string;
    }) => api.submitDecision(incidentId, payload),
    onSuccess: () => {
      setActionError(null);
      setEditMode(false);
      setRejectMode(false);
      void qc.invalidateQueries({ queryKey: ['incident', incidentId] });
      void qc.invalidateQueries({ queryKey: ['incidents'] });
      void qc.invalidateQueries({ queryKey: ['erp-state'] });
    },
    onError: (err) => {
      setActionError(err instanceof Error ? err.message : 'Decision failed');
    },
  });

  // Keyboard shortcuts: A = approve, E = toggle edit, R = toggle reject
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
      if (!canDecide || decisionMut.isPending) return;
      if (e.key.toLowerCase() === 'a') {
        e.preventDefault();
        decisionMut.mutate({ decision: 'approved', comment: 'Approved via keyboard shortcut' });
      } else if (e.key.toLowerCase() === 'e') {
        e.preventDefault();
        setRejectMode(false);
        setEditMode((v) => !v);
      } else if (e.key.toLowerCase() === 'r') {
        e.preventDefault();
        setEditMode(false);
        setRejectMode((v) => !v);
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [canDecide, decisionMut]);

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading incident...</div>;
  if (error || !data) {
    return (
      <div className="p-6 text-sm text-red-600">
        {error instanceof Error ? error.message : 'Incident not found'}
      </div>
    );
  }

  const activeCitation = latest?.citations.find((c) => c.id === selectedCitationId) ?? null;
  const erpTerms = extractErpTerms(data.masked_text);
  const sanitizeStep = data.agent_steps.find((s) => s.step_name === 'sanitize');
  const policyStep = data.agent_steps.find((s) => s.step_name === 'policy');
  const triageStep = data.agent_steps.find((s) => s.step_name === 'triage');
  const piiMaskedAny = data.masked_text.includes('_REDACTED]');
  const topSim = Number(policyStep?.output.top_sim ?? 0);
  const minSim = Number(policyStep?.output.min_sim ?? 0.45);
  const autoThresh = Number(policyStep?.output.auto_threshold ?? 0.7);
  const sensitiveAction = Boolean(triageStep?.output.contains_sensitive_action);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            &larr; Back to Inbox
          </button>
          <h2 className="text-balance text-xl font-bold text-slate-900">Incident #{data.id}</h2>
          <StatusBadge status={data.status} />
        </div>
        <div className="text-xs text-slate-500">
          Shortcuts: <kbd className="rounded border px-1.5 py-0.5">A</kbd> Approve{' '}
          <kbd className="rounded border px-1.5 py-0.5">E</kbd> Edit{' '}
          <kbd className="rounded border px-1.5 py-0.5">R</kbd> Reject
        </div>
      </div>

      {/* 5-Stage Governance Pipeline Anchor */}
      <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-sm sm:grid-cols-5">
        {[
          { key: 'sanitize', label: '1. PII Mask', done: Boolean(sanitizeStep) },
          { key: 'triage', label: '2. AI Triage', done: Boolean(triageStep) },
          {
            key: 'retrieve',
            label: '3. Hybrid RAG',
            done: data.agent_steps.some((s) => s.step_name === 'retrieve'),
          },
          { key: 'policy', label: '4. Policy Gate', done: Boolean(policyStep) },
          {
            key: 'execute',
            label: '5. Execute / Queue',
            done: ['auto_resolved', 'resolved', 'escalated'].includes(data.status),
          },
        ].map((stage) => (
          <div
            key={stage.key}
            className={`flex items-center justify-between rounded-lg border px-3 py-2 text-xs font-medium ${
              stage.done
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-slate-200 bg-slate-50 text-slate-500'
            }`}
          >
            <span>{stage.label}</span>
            <span className="font-mono text-[11px]">{stage.done ? 'OK' : '...'}</span>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {/* Masked Ticket + Plain-English ERP Glossary */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Masked Ticket &amp; Triage
                </h3>
                {piiMaskedAny && (
                  <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                    PII Redacted Before LLM
                  </span>
                )}
              </div>
              <div className="flex gap-2 font-mono text-xs">
                <span className="rounded bg-slate-100 px-2 py-0.5">module: {data.module ?? '—'}</span>
                <span className="rounded bg-slate-100 px-2 py-0.5">priority: {data.priority ?? '—'}</span>
                {data.error_code && (
                  <span className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-700">
                    code: {data.error_code}
                  </span>
                )}
              </div>
            </div>
            <p className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-sm text-slate-800">
              {data.masked_text}
            </p>

            {erpTerms.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Plain-English ERP Context:
                </span>
                {erpTerms.map((term) => (
                  <span
                    key={term.code}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700"
                  >
                    <span className="font-mono font-semibold text-indigo-700">{term.code}</span>
                    <span>= {term.meaning}</span>
                  </span>
                ))}
              </div>
            )}

            {sanitizeStep && (
              <div className="mt-2 text-[11px] text-slate-500">
                PII Check: {JSON.stringify(sanitizeStep.output.redactions ?? {})}
              </div>
            )}
          </div>

          {/* Proposal + Deterministic Policy Gates + Citations */}
          {latest && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Proposed Resolution ({latest.action_type})
                </h3>
                <div className="flex flex-wrap items-center gap-2">
                  <RiskBadge risk={latest.risk} />
                  <RouteBadge route={latest.route} />
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">
                    confidence: {(latest.composite_confidence * 100).toFixed(0)}%
                  </span>
                </div>
              </div>

              <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
                Policy Route Reason: {latest.route_reason}
              </div>

              {policyStep && (
                <div className="mt-3 grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-4">
                  <div>
                    <div className="text-slate-500">Action Risk Gate</div>
                    <div className="font-semibold text-slate-900">{latest.risk.toUpperCase()}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Sensitive Topic</div>
                    <div className="font-semibold text-slate-900">
                      {sensitiveAction ? 'Yes (Blocked Auto)' : 'No'}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Top Similarity</div>
                    <div className="font-mono font-semibold text-slate-900">
                      {topSim.toFixed(2)} (min {minSim.toFixed(2)})
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Composite Score</div>
                    <div className="font-mono font-semibold text-slate-900">
                      {latest.composite_confidence.toFixed(2)} (gate {autoThresh.toFixed(2)})
                    </div>
                  </div>
                </div>
              )}

              <div className="mt-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Resolution Steps
                </h4>
                <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm text-slate-800">
                  {latest.steps.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </div>

              <div className="mt-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Rationale
                </h4>
                <p className="mt-1 text-sm text-slate-700">{latest.rationale}</p>
              </div>

              <div className="mt-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Evidence Citations
                </h4>
                {latest.citations.length === 0 ? (
                  <p className="mt-1 text-xs text-slate-500">No KB runbook citations attached.</p>
                ) : (
                  <div className="mt-2 space-y-2">
                    <div className="flex flex-wrap gap-2">
                      {latest.citations.map((cit) => (
                        <button
                          key={cit.id}
                          type="button"
                          onClick={() => setSelectedCitationId(cit.id)}
                          className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                            selectedCitationId === cit.id
                              ? 'border-indigo-500 bg-indigo-50 text-indigo-700'
                              : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                          }`}
                        >
                          [{cit.doc_code ?? `KB-${cit.id}`}] {cit.title}
                        </button>
                      ))}
                    </div>
                    {activeCitation && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                        <div className="font-semibold text-slate-900">
                          {activeCitation.doc_code ?? `Doc #${activeCitation.id}`} — {activeCitation.title}
                        </div>
                        <p className="mt-1 whitespace-pre-wrap">{activeCitation.snippet}</p>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Human-in-the-loop Decision Controls */}
              {canDecide && (
                <div className="mt-6 border-t border-slate-200 pt-4">
                  {actionError && (
                    <div className="mb-3 rounded border border-red-200 bg-red-50 p-2 text-xs text-red-700">
                      {actionError}
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={decisionMut.isPending}
                      onClick={() => decisionMut.mutate({ decision: 'approved', comment })}
                      className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Approve &amp; Execute
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRejectMode(false);
                        setEditMode((v) => !v);
                      }}
                      className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      Edit Steps
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEditMode(false);
                        setRejectMode((v) => !v);
                      }}
                      className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-sm font-semibold text-rose-800 hover:bg-rose-100"
                    >
                      Reject &amp; Escalate
                    </button>
                  </div>

                  {(editMode || rejectMode) && (
                    <div className="mt-4 space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                      {editMode && (
                        <div>
                          <label className="block text-xs font-semibold text-slate-700">
                            Edited Steps (one per line)
                          </label>
                          <textarea
                            rows={4}
                            value={editedStepsText}
                            onChange={(e) => setEditedStepsText(e.target.value)}
                            className="mt-1 w-full rounded border border-slate-300 p-2 text-sm"
                          />
                        </div>
                      )}

                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        <div>
                          <label className="block text-xs font-semibold text-slate-700">
                            Reason Tag (required)
                          </label>
                          <select
                            aria-label="Reason tag"
                            value={reasonTag}
                            onChange={(e) => setReasonTag(e.target.value)}
                            className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                          >
                            {REASON_TAGS.map((t) => (
                              <option key={t.value} value={t.value}>
                                {t.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label className="block text-xs font-semibold text-slate-700">
                            Reviewer Comment
                          </label>
                          <input
                            type="text"
                            value={comment}
                            onChange={(e) => setComment(e.target.value)}
                            placeholder="Optional context for KB candidate"
                            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                          />
                        </div>
                      </div>

                      <div className="flex justify-end">
                        <button
                          type="button"
                          disabled={decisionMut.isPending}
                          onClick={() => {
                            if (editMode) {
                              const steps = editedStepsText
                                .split('\n')
                                .map((s) => s.trim())
                                .filter(Boolean);
                              decisionMut.mutate({
                                decision: 'edited',
                                edited_steps: steps,
                                reason_tag: reasonTag,
                                comment,
                              });
                            } else {
                              decisionMut.mutate({
                                decision: 'rejected',
                                reason_tag: reasonTag,
                                comment,
                              });
                            }
                          }}
                          className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700"
                        >
                          {editMode ? 'Save Edits & Execute' : 'Confirm Reject'}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {latest.decisions.length > 0 && (
                <div className="mt-4 border-t border-slate-200 pt-3">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Recorded Human Decisions
                  </h4>
                  <ul className="mt-2 space-y-1 text-xs text-slate-700">
                    {latest.decisions.map((d) => (
                      <li key={d.id} className="rounded bg-slate-50 px-2.5 py-1.5">
                        <span className="font-semibold">{d.decision}</span> by {d.actor_label}
                        {d.reason_tag ? ` [${d.reason_tag}]` : ''}
                        {d.comment ? ` — "${d.comment}"` : ''}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {data.executions && data.executions.length > 0 && (
                <div className="mt-4 border-t border-slate-200 pt-3">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Idempotent Connector Execution
                  </h4>
                  <div className="mt-2 space-y-2">
                    {data.executions.map((ex) => (
                      <div
                        key={ex.id}
                        className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                          <span>
                            {ex.connector_name} &rarr; {ex.action_type} ({ex.status})
                          </span>
                          <span className="font-mono text-[11px] text-emerald-700">
                            key: {ex.idempotency_key}
                          </span>
                        </div>
                        <div className="mt-1">
                          {String(ex.result.message ?? JSON.stringify(ex.result))}
                        </div>
                        {typeof ex.result.issue_url === 'string' && (
                          <a
                            href={ex.result.issue_url}
                            target="_blank"
                            rel="noreferrer"
                            className="mt-1.5 inline-block font-semibold text-indigo-700 underline"
                          >
                            Open GitHub Issue #{String(ex.result.issue_number ?? '')} &rarr;
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Agent Trace Timeline */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Agent Trace Timeline
          </h3>
          <ol className="mt-4 space-y-3 border-l-2 border-slate-200 pl-4">
            {data.agent_steps.map((step) => (
              <li key={step.id} className="relative text-xs">
                <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-indigo-500" />
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span>{step.step_name}</span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {step.latency_ms}ms{step.cached ? ' (cached)' : ''}
                  </span>
                </div>
                {step.model && (
                  <div className="text-[11px] text-slate-500">
                    {step.model} • {step.tokens_in}/{step.tokens_out} tok
                  </div>
                )}
                {step.error && (
                  <div className="mt-1 rounded bg-red-50 p-1.5 text-red-700">{step.error}</div>
                )}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  );
}
