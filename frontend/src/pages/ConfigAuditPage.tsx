import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';

export function ConfigAuditPage() {
  const qc = useQueryClient();
  const [name, setName] = useState('SAP-style OB52 Baseline Check');
  const [baselineText, setBaselineText] = useState(
    JSON.stringify({ require_dual_control: true, open_periods_max: 2, sap_all: false }, null, 2),
  );
  const [snapshotText, setSnapshotText] = useState(
    JSON.stringify({ require_dual_control: false, open_periods_max: 2, sap_all: true }, null, 2),
  );
  const [parseErr, setParseErr] = useState<string | null>(null);

  const { data } = useQuery({
    queryKey: ['config-audits'],
    queryFn: () => api.listConfigAudits(),
  });

  const runMut = useMutation({
    mutationFn: (payload: {
      name: string;
      baseline: Record<string, unknown>;
      snapshot: Record<string, unknown>;
    }) => api.runConfigAudit(payload.name, payload.baseline, payload.snapshot),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['config-audits'] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Config Drift Audit (Phase 10)</h2>
        <p className="text-sm text-slate-500">
          Compare a JSON ERP config snapshot against baseline using deterministic drift/forbidden rules.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          try {
            const baseline = JSON.parse(baselineText) as Record<string, unknown>;
            const snapshot = JSON.parse(snapshotText) as Record<string, unknown>;
            setParseErr(null);
            runMut.mutate({ name, baseline, snapshot });
          } catch (err) {
            setParseErr(err instanceof Error ? err.message : 'Invalid JSON');
          }
        }}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div>
          <label className="block text-xs font-semibold text-slate-700">Audit Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700">Baseline JSON</label>
            <textarea
              rows={5}
              value={baselineText}
              onChange={(e) => setBaselineText(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Snapshot JSON</label>
            <textarea
              rows={5}
              value={snapshotText}
              onChange={(e) => setSnapshotText(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
            />
          </div>
        </div>
        {parseErr && <p className="text-xs text-red-600">{parseErr}</p>}
        <button
          type="submit"
          disabled={runMut.isPending}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Run Drift Audit
        </button>
      </form>

      <div className="space-y-3">
        {data?.items.map((item) => (
          <div key={item.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-slate-900">{item.name}</h3>
              <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800">
                {item.status} ({item.findings.length} findings)
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-700">{item.explanation}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
