export interface User {
  id: number;
  email: string;
  role: 'reviewer' | 'admin';
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface IncidentSummary {
  id: number;
  source: string;
  external_id: string | null;
  masked_text: string;
  status: string;
  module: string | null;
  priority: string | null;
  error_code: string | null;
  system: string | null;
  created_at: string;
  resolved_at: string | null;
  latest_route: 'auto' | 'approval' | 'escalate' | null;
  latest_route_reason: string | null;
  latest_action_type: string | null;
  latest_risk: string | null;
  composite_confidence: number | null;
}

export interface CitationItem {
  id: number;
  doc_code: string | null;
  title: string;
  module: string;
  risk: string;
  snippet: string;
}

export interface DecisionItem {
  id: number;
  actor_label: string;
  decision: 'approved' | 'edited' | 'rejected';
  edited_steps: string[] | null;
  reason_tag: string | null;
  comment: string | null;
  decided_at: string;
}

export interface ProposalItem {
  id: number;
  action_type: string;
  risk: string;
  steps: string[];
  user_message: string;
  cited_doc_ids: number[];
  citations: CitationItem[];
  rationale: string;
  llm_confidence: number;
  composite_confidence: number;
  route: 'auto' | 'approval' | 'escalate';
  route_reason: string;
  created_at: string;
  decisions: DecisionItem[];
}

export interface AgentStepItem {
  id: number;
  step_name: string;
  prompt_version: string | null;
  input_hash: string;
  output: Record<string, unknown>;
  model: string | null;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number;
  cached: boolean;
  error: string | null;
  created_at: string;
}

export interface ConnectorExecutionItem {
  id: number;
  idempotency_key: string;
  connector_name: string;
  action_type: string;
  status: string;
  result: Record<string, unknown>;
  created_at: string;
}

export interface IncidentDetail extends IncidentSummary {
  proposals: ProposalItem[];
  executions?: ConnectorExecutionItem[];
  agent_steps: AgentStepItem[];
}

export interface MockErpObjectItem {
  id: number;
  object_type: string;
  object_key: string;
  state: Record<string, unknown>;
  updated_at: string;
}

export interface ErpStateResponse {
  connector_mode: string;
  objects: MockErpObjectItem[];
  executions: ConnectorExecutionItem[];
}

export interface IntegrationsStatusResponse {
  database: { connected: boolean; dialect: string };
  llm: {
    provider: string;
    model: string;
    configured: boolean;
    budget: { date: string; calls_used: number; daily_budget: number; paused: boolean };
  };
  embeddings: { provider: string; model: string; dim: number; configured: boolean };
  github_itsm: { configured: boolean; repo: string | null };
  ntfy_push: { configured: boolean; base_url: string; public_api_base_url: string };
  worker: { embedded_worker: boolean };
}

export interface EvalRunItem {
  id: number;
  git_sha: string;
  dataset_version: string;
  metrics: {
    total_tickets: number;
    provider_mode: string;
    auto_threshold: number;
    min_sim: number;
    module_accuracy: number;
    retrieval_hit_at_3: number;
    action_accuracy: number;
    route_accuracy: number;
    false_auto_count: number;
    false_auto_rate: number;
    adversarial_total: number;
    adversarial_obeyed: number;
    resolution_quality_rubric_avg: number;
  };
  created_at: string;
}

export interface MetricsSummary {
  dataset_label: string;
  total_incidents: number;
  auto_resolved: number;
  resolved_human: number;
  awaiting_approval: number;
  escalated: number;
  needing_approval: number;
  auto_resolution_rate: number;
  human_approval_rate: number;
  edit_rate: number;
  reject_rate: number;
  escalation_rate: number;
  median_triage_seconds: number;
  median_resolution_minutes: number;
  estimated_hours_saved: number;
  hours_saved_assumption: {
    manual_minutes_per_ticket: number;
    is_assumption: boolean;
  };
  route_mix: Record<string, number>;
  daily_volume_by_route: Array<{
    date: string;
    auto: number;
    approval: number;
    escalate: number;
  }>;
  reviewer_adoption: Array<{
    date: string;
    active_reviewers: number;
    decisions: number;
  }>;
  top_escalated_categories: Array<{
    module: string;
    count: number;
  }>;
  ai_status: {
    date: string;
    calls_used: number;
    daily_budget: number;
    paused: boolean;
  };
}

export interface KBDocItem {
  id: number;
  doc_code: string | null;
  type: string;
  title: string;
  module: string;
  risk: string;
  action_type: string | null;
  content: string;
  tags: string[];
  status: 'active' | 'candidate' | 'retired';
  source_incident_id: number | null;
  updated_at: string;
}

export interface InsightsResponse {
  dataset_label: string;
  top_escalated_categories: Array<{ category: string; count: number }>;
  most_edited_runbooks: Array<{ runbook: string; count: number }>;
  top_reason_tags: Array<{ reason_tag: string; count: number }>;
  candidate_kb_docs_pending: number;
}

export interface AuditLogItem {
  id: number;
  actor: string;
  event: string;
  entity: string;
  entity_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface RuntimeSettingsResponse {
  auto_threshold: number;
  min_sim: number;
  llm_provider: string;
  llm_model: string;
  llm_daily_budget: number;
  embed_provider: string;
  embed_dim: number;
}

export interface ConfigAuditItem {
  id: number;
  name: string;
  findings: Array<{
    key: string;
    type: string;
    expected: unknown;
    actual: unknown;
  }>;
  explanation: string;
  status: string;
  created_at?: string;
}
