import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';

export function SettingsPage() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ['settings'],
    queryFn: () => api.getSettings(),
  });

  const [autoThreshold, setAutoThreshold] = useState('0.70');
  const [minSim, setMinSim] = useState('0.45');

  useEffect(() => {
    if (data) {
      setAutoThreshold(String(data.auto_threshold));
      setMinSim(String(data.min_sim));
    }
  }, [data]);

  const saveMut = useMutation({
    mutationFn: () => api.updateSettings(Number(autoThreshold), Number(minSim)),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['settings'] }),
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading settings...</div>;
  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {(error as Error).message}
      </div>
    );
  }

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Policy &amp; Runtime Settings</h2>
        <p className="text-sm text-slate-500">
          Admin-only controls for deterministic auto-resolution thresholds.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          saveMut.mutate();
        }}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div>
          <label className="block text-sm font-medium text-slate-700">
            AUTO_THRESHOLD (composite confidence gate)
          </label>
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={autoThreshold}
            onChange={(e) => setAutoThreshold(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">
            MIN_SIM (minimum top-1 retrieval similarity)
          </label>
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={minSim}
            onChange={(e) => setMinSim(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={saveMut.isPending}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          {saveMut.isPending ? 'Saving...' : 'Save Thresholds'}
        </button>

        {saveMut.isSuccess && (
          <p className="text-xs font-medium text-emerald-700">Thresholds updated successfully.</p>
        )}
      </form>

      {data && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-600 shadow-sm">
          <h3 className="mb-2 font-semibold uppercase tracking-wider text-slate-500">
            Environment Configuration
          </h3>
          <dl className="grid grid-cols-2 gap-y-1.5 font-mono">
            <dt>LLM Provider:</dt>
            <dd>{data.llm_provider}</dd>
            <dt>LLM Model:</dt>
            <dd>{data.llm_model}</dd>
            <dt>Daily Budget:</dt>
            <dd>{data.llm_daily_budget} calls/day</dd>
            <dt>Embed Provider:</dt>
            <dd>
              {data.embed_provider} ({data.embed_dim}d)
            </dd>
          </dl>
        </div>
      )}
    </div>
  );
}
