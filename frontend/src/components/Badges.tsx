export function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    auto_resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    awaiting_approval: 'bg-amber-50 text-amber-800 border-amber-200',
    escalated: 'bg-rose-50 text-rose-700 border-rose-200',
    failed: 'bg-red-100 text-red-800 border-red-300',
    new: 'bg-slate-100 text-slate-700 border-slate-200',
    triaged: 'bg-sky-50 text-sky-700 border-sky-200',
    proposed: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${styles[status] ?? 'bg-slate-100 text-slate-700 border-slate-200'}`}
    >
      {status.replace('_', ' ')}
    </span>
  );
}

export function RouteBadge({ route }: { route: string | null }) {
  if (!route) return <span className="text-xs text-slate-400">—</span>;
  const styles: Record<string, string> = {
    auto: 'bg-emerald-100 text-emerald-800',
    approval: 'bg-amber-100 text-amber-800',
    escalate: 'bg-rose-100 text-rose-800',
  };
  return (
    <span className={`inline-flex rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${styles[route] ?? 'bg-slate-100 text-slate-700'}`}>
      {route}
    </span>
  );
}

export function RiskBadge({ risk }: { risk: string | null }) {
  if (!risk) return null;
  const styles: Record<string, string> = {
    low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    medium: 'bg-amber-50 text-amber-700 border-amber-200',
    high: 'bg-rose-50 text-rose-700 border-rose-200',
    'n/a': 'bg-slate-100 text-slate-600 border-slate-200',
  };
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${styles[risk] ?? 'bg-slate-100 text-slate-600 border-slate-200'}`}>
      risk: {risk}
    </span>
  );
}

