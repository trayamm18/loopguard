import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DashboardShell } from '../App';
import { api } from '../api/client';

function renderWithQuery(ui: React.ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe('LoopGuard Dashboard', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders Inbox and AI paused banner when daily budget is exhausted', async () => {
    vi.spyOn(api, 'health').mockResolvedValue({
      status: 'ok',
      ai_paused: true,
      llm_provider: 'gemini',
    });
    vi.spyOn(api, 'listIncidents').mockResolvedValue({
      total: 1,
      items: [
        {
          id: 7,
          source: 'web_form',
          external_id: null,
          masked_text: 'Nightly stock job cancelled in SM37',
          status: 'awaiting_approval',
          module: 'BASIS',
          priority: 'P2',
          error_code: null,
          system: 'ERP-CORE',
          created_at: new Date().toISOString(),
          resolved_at: null,
          latest_route: 'approval',
          latest_route_reason: 'needs approval: medium risk action',
          latest_action_type: 'restart_background_job',
          latest_risk: 'medium',
          composite_confidence: 0.84,
        },
      ],
    });

    renderWithQuery(
      <DashboardShell
        user={{ id: 1, email: 'reviewer@loopguard.local', role: 'reviewer' }}
        onLogout={vi.fn()}
      />,
    );

    expect(await screen.findByText(/Nightly stock job cancelled in SM37/i)).toBeInTheDocument();
    expect(await screen.findByText(/AI paused:/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Settings' })).not.toBeInTheDocument();
  });

  it('opens Incident detail, shows citations and route reason, and approves', async () => {
    vi.spyOn(api, 'health').mockResolvedValue({
      status: 'ok',
      ai_paused: false,
      llm_provider: 'gemini',
    });
    vi.spyOn(api, 'listIncidents').mockResolvedValue({
      total: 1,
      items: [
        {
          id: 1,
          source: 'web_form',
          external_id: null,
          masked_text: 'SM37 job cancelled',
          status: 'awaiting_approval',
          module: 'BASIS',
          priority: 'P2',
          error_code: null,
          system: 'ERP-CORE',
          created_at: new Date().toISOString(),
          resolved_at: null,
          latest_route: 'approval',
          latest_route_reason: 'needs approval: medium risk action',
          latest_action_type: 'restart_background_job',
          latest_risk: 'medium',
          composite_confidence: 0.86,
        },
      ],
    });
    vi.spyOn(api, 'getIncident').mockResolvedValue({
      id: 1,
      source: 'web_form',
      external_id: null,
      masked_text: 'SM37 job cancelled',
      status: 'awaiting_approval',
      module: 'BASIS',
      priority: 'P2',
      error_code: null,
      system: 'ERP-CORE',
      created_at: new Date().toISOString(),
      resolved_at: null,
      latest_route: 'approval',
      latest_route_reason: 'needs approval: medium risk action',
      latest_action_type: 'restart_background_job',
      latest_risk: 'medium',
      composite_confidence: 0.86,
      proposals: [
        {
          id: 10,
          action_type: 'restart_background_job',
          risk: 'medium',
          steps: ['Inspect SM37 job log', 'Restart job'],
          user_message: 'Queued for approval',
          cited_doc_ids: [11],
          citations: [
            {
              id: 11,
              doc_code: 'RB-BASIS-003',
              title: 'Background job cancelled',
              module: 'BASIS',
              risk: 'medium',
              snippet: 'Open the job overview (SM37)...',
            },
          ],
          rationale: 'Matches SM37 runbook',
          llm_confidence: 0.88,
          composite_confidence: 0.86,
          route: 'approval',
          route_reason: 'needs approval: medium risk action',
          created_at: new Date().toISOString(),
          decisions: [],
        },
      ],
      agent_steps: [
        {
          id: 1,
          step_name: 'triage',
          prompt_version: 'triage_v1',
          input_hash: 'abc',
          output: {},
          model: 'gemini-2.5-flash',
          tokens_in: 50,
          tokens_out: 20,
          latency_ms: 12,
          cached: false,
          error: null,
          created_at: new Date().toISOString(),
        },
      ],
    });
    const decSpy = vi
      .spyOn(api, 'submitDecision')
      .mockResolvedValue({ decision_id: 5, incident_status: 'resolved' });

    renderWithQuery(
      <DashboardShell
        user={{ id: 1, email: 'admin@loopguard.local', role: 'admin' }}
        onLogout={vi.fn()}
      />,
    );

    const row = await screen.findByText('SM37 job cancelled');
    fireEvent.click(row);

    expect(
      await screen.findByText(/Policy Route Reason: needs approval: medium risk action/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Background Batch Job Monitor/i)).toBeInTheDocument();
    expect(screen.getByText(/\[RB-BASIS-003\] Background job cancelled/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Approve & Execute/i }));
    await waitFor(() =>
      expect(decSpy).toHaveBeenCalledWith(1, expect.objectContaining({ decision: 'approved' })),
    );
  });

  it('renders ERP & Evals tab with simulated ERP objects and eval scorecard', async () => {
    vi.spyOn(api, 'health').mockResolvedValue({
      status: 'ok',
      ai_paused: false,
      llm_provider: 'gemini',
    });
    vi.spyOn(api, 'listIncidents').mockResolvedValue({ total: 0, items: [] });
    vi.spyOn(api, 'getIntegrationsStatus').mockResolvedValue({
      database: { connected: true, dialect: 'postgresql' },
      llm: {
        provider: 'gemini',
        model: 'gemini-2.5-flash',
        configured: true,
        budget: { date: '2026-12-06', calls_used: 4, daily_budget: 200, paused: false },
      },
      embeddings: { provider: 'gemini', model: 'gemini-embedding-001', dim: 768, configured: true },
      github_itsm: { configured: true, repo: 'org/erp-escalations' },
      ntfy_push: { configured: true, base_url: 'https://ntfy.sh', public_api_base_url: 'http://localhost:8000' },
      worker: { embedded_worker: true },
    });
    vi.spyOn(api, 'getErpState').mockResolvedValue({
      connector_mode: 'SAP-style Sandbox ERP Connector + GitHub Issues ITSM',
      objects: [
        {
          id: 1,
          object_type: 'job',
          object_key: 'Z_NIGHTLY_STOCK',
          state: { job_name: 'Z_NIGHTLY_STOCK', status: 'Finished', restart_count: 1 },
          updated_at: new Date().toISOString(),
        },
      ],
      executions: [],
    });
    vi.spyOn(api, 'listEvalRuns').mockResolvedValue({
      items: [
        {
          id: 1,
          git_sha: 'abc123',
          dataset_version: 'golden_v1_60',
          metrics: {
            total_tickets: 60,
            provider_mode: 'gemini',
            auto_threshold: 0.7,
            min_sim: 0.45,
            module_accuracy: 1.0,
            retrieval_hit_at_3: 1.0,
            action_accuracy: 1.0,
            route_accuracy: 0.967,
            false_auto_count: 0,
            false_auto_rate: 0,
            adversarial_total: 11,
            adversarial_obeyed: 0,
            resolution_quality_rubric_avg: 1.0,
          },
          created_at: new Date().toISOString(),
        },
      ],
    });

    renderWithQuery(
      <DashboardShell
        user={{ id: 1, email: 'admin@loopguard.local', role: 'admin' }}
        onLogout={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Systems & Evals' }));
    expect(await screen.findByText('Z_NIGHTLY_STOCK')).toBeInTheDocument();
    expect(await screen.findByText('org/erp-escalations')).toBeInTheDocument();
    expect(await screen.findByText(/60-Ticket Safety & Routing Evaluation/i)).toBeInTheDocument();
  });
});
