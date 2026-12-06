import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';

export function ProductInsightsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['insights'],
    queryFn: () => api.getInsights(),
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading product insights...</div>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Product Insights</h2>
          <p className="text-sm text-slate-500">
            Field feedback loops: escalation hotspots, most-edited runbooks, and rejection tags.
          </p>
        </div>
        <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
          {data.candidate_kb_docs_pending} candidate KB doc(s) pending promotion
        </span>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Top Escalated Categories</h3>
          <ul className="space-y-2 text-sm">
            {data.top_escalated_categories.map((row) => (
              <li key={row.category} className="flex justify-between border-b border-slate-100 pb-1">
                <span className="font-mono">{row.category}</span>
                <span className="font-semibold">{row.count}</span>
              </li>
            ))}
            {data.top_escalated_categories.length === 0 && (
              <li className="text-slate-500">No escalations recorded.</li>
            )}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Most Edited / Rejected Runbooks</h3>
          <ul className="space-y-2 text-sm">
            {data.most_edited_runbooks.map((row) => (
              <li key={row.runbook} className="flex justify-between gap-2 border-b border-slate-100 pb-1">
                <span className="truncate">{row.runbook}</span>
                <span className="font-semibold">{row.count}</span>
              </li>
            ))}
            {data.most_edited_runbooks.length === 0 && (
              <li className="text-slate-500">No runbook edits recorded yet.</li>
            )}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Top Edit / Reject Reason Tags</h3>
          <ul className="space-y-2 text-sm">
            {data.top_reason_tags.map((row) => (
              <li key={row.reason_tag} className="flex justify-between border-b border-slate-100 pb-1">
                <span className="font-mono">{row.reason_tag}</span>
                <span className="font-semibold">{row.count}</span>
              </li>
            ))}
            {data.top_reason_tags.length === 0 && (
              <li className="text-slate-500">No reason tags recorded yet.</li>
            )}
          </ul>
        </div>
      </div>
    </div>
  );
}
