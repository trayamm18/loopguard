import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';

export function AuditLogPage() {
  const [eventFilter, setEventFilter] = useState('');
  const { data, isLoading } = useQuery({
    queryKey: ['audit', eventFilter],
    queryFn: () => api.listAudit(eventFilter || undefined),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Audit Log</h2>
          <p className="text-sm text-slate-500">
            Append-only log of intake, approvals, connector executions, and config updates.
          </p>
        </div>
        <input
          type="text"
          value={eventFilter}
          onChange={(e) => setEventFilter(e.target.value)}
          placeholder="Filter by event name..."
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
        />
      </div>

      {isLoading && <div className="text-sm text-slate-500">Loading audit events...</div>}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-xs">
          <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Actor</th>
              <th className="px-4 py-3">Event</th>
              <th className="px-4 py-3">Entity</th>
              <th className="px-4 py-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data?.items.map((row) => (
              <tr key={row.id}>
                <td className="whitespace-nowrap px-4 py-2.5 font-mono text-slate-500">
                  {new Date(row.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-2.5 font-medium text-slate-800">{row.actor}</td>
                <td className="px-4 py-2.5 font-mono text-indigo-700">{row.event}</td>
                <td className="px-4 py-2.5 font-mono">
                  {row.entity}#{row.entity_id}
                </td>
                <td className="max-w-md truncate px-4 py-2.5 font-mono text-slate-600">
                  {JSON.stringify(row.details)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
