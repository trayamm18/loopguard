import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from 'chart.js';
import { useQuery } from '@tanstack/react-query';
import { Bar, Doughnut } from 'react-chartjs-2';
import { api } from '../api/client';

ChartJS.register(CategoryScale, LinearScale, BarElement, ArcElement, Tooltip, Legend);

export function MetricsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['metrics'],
    queryFn: () => api.getMetrics(),
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading metrics...</div>;
  if (error || !data) {
    return (
      <div className="p-6 text-sm text-red-600">
        {error instanceof Error ? error.message : 'Failed to load metrics'}
      </div>
    );
  }

  const dailyLabels = data.daily_volume_by_route.map((d) => d.date);
  const dailyData = {
    labels: dailyLabels,
    datasets: [
      {
        label: 'Auto',
        data: data.daily_volume_by_route.map((d) => d.auto),
        backgroundColor: '#10b981',
      },
      {
        label: 'Approval',
        data: data.daily_volume_by_route.map((d) => d.approval),
        backgroundColor: '#f59e0b',
      },
      {
        label: 'Escalate',
        data: data.daily_volume_by_route.map((d) => d.escalate),
        backgroundColor: '#f43f5e',
      },
    ],
  };

  const mixData = {
    labels: ['Auto', 'Approval', 'Escalate'],
    datasets: [
      {
        data: [
          data.route_mix.auto ?? 0,
          data.route_mix.approval ?? 0,
          data.route_mix.escalate ?? 0,
        ],
        backgroundColor: ['#10b981', '#f59e0b', '#f43f5e'],
      },
    ],
  };

  const cards = [
    { label: 'Total Incidents', value: String(data.total_incidents) },
    { label: 'Auto-Resolution Rate', value: `${(data.auto_resolution_rate * 100).toFixed(1)}%` },
    { label: 'Human Approval Rate', value: `${(data.human_approval_rate * 100).toFixed(1)}%` },
    { label: 'Edit Rate', value: `${(data.edit_rate * 100).toFixed(1)}%` },
    { label: 'Reject Rate', value: `${(data.reject_rate * 100).toFixed(1)}%` },
    { label: 'Escalation Rate', value: `${(data.escalation_rate * 100).toFixed(1)}%` },
    { label: 'Median Triage Time', value: `${data.median_triage_seconds}s` },
    {
      label: 'Est. Hours Saved (ASSUMPTION)',
      value: `${data.estimated_hours_saved}h`,
      sub: `Assumes ${data.hours_saved_assumption.manual_minutes_per_ticket}m manual handling/ticket`,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-balance text-xl font-bold text-slate-900">
            Adoption &amp; Operations Metrics
          </h2>
          <p className="text-pretty text-sm text-slate-500">
            Tracking automation safety, reviewer adoption, and triage throughput.
          </p>
        </div>
        <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
          Dataset: {data.dataset_label}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">{c.label}</div>
            <div className="mt-1 text-2xl font-bold tabular-nums text-slate-900">{c.value}</div>
            {c.sub && <div className="mt-1 text-[11px] text-amber-700">{c.sub}</div>}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Daily Volume by Route</h3>
          <Bar
            data={dailyData}
            options={{ responsive: true, scales: { x: { stacked: true }, y: { stacked: true } } }}
          />
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Route Mix</h3>
          <Doughnut data={mixData} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Top Escalated Categories</h3>
          <ul className="space-y-2 text-sm">
            {data.top_escalated_categories.map((cat) => (
              <li key={cat.module} className="flex justify-between border-b border-slate-100 pb-1">
                <span className="font-mono">{cat.module}</span>
                <span className="font-semibold">{cat.count}</span>
              </li>
            ))}
            {data.top_escalated_categories.length === 0 && (
              <li className="text-slate-500">No escalations recorded.</li>
            )}
          </ul>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Reviewer Adoption by Day</h3>
          <ul className="space-y-2 text-sm">
            {data.reviewer_adoption.map((row) => (
              <li key={row.date} className="flex justify-between border-b border-slate-100 pb-1">
                <span className="font-mono">{row.date}</span>
                <span>
                  {row.active_reviewers} active reviewer(s) • {row.decisions} decisions
                </span>
              </li>
            ))}
            {data.reviewer_adoption.length === 0 && (
              <li className="text-slate-500">No reviewer decisions yet.</li>
            )}
          </ul>
        </div>
      </div>
    </div>
  );
}
