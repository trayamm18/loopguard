# LoopGuard Architecture

## Core Design Principles

1. **The LLM proposes, deterministic code decides.** `policy.py` enforces risk tiers (`low`, `medium`, `high`), sensitive action flags, retrieval similarity (`MIN_SIM`), and composite confidence (`AUTO_THRESHOLD`). Medium/high-risk actions can never auto-execute regardless of model output.
2. **Ticket text is untrusted data.** Tickets undergo PII masking (`pii.py`) before any LLM call, are wrapped in `<ticket>...</ticket>` delimiters, and the LLM only has read-only tool access (`tools.py`, capped at 4 calls and 30s).
3. **Full replayability & auditability.** Every pipeline stage (`sanitize`, `triage`, `retrieve`, `propose`, `policy`, `execute`) writes structured records to `agent_steps`, while intake, approvals, and connector calls write append-only rows to `audit_log`.
4. **Quota resilience.** `LLMClient` caches responses by `sha256(prompt_version + model + schema + prompts)`, retries transient 429/5xx errors with exponential backoff + jitter, and enforces `LLM_DAILY_BUDGET`. When budget is exhausted, the worker defers queued jobs and the UI displays an `AI paused` banner.

## Data Flow

1. `POST /incidents` or `POST /webhooks/ticket` (HMAC-SHA256 verified, deduplicated on `external_id`) stores the incident and enqueues a `jobs` row.
2. `worker.py` claims due jobs via PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`.
3. `orchestrator.py` runs `sanitize -> triage -> retrieve -> propose -> policy -> route`.
4. `auto` routes execute via `MockErpConnector` with an idempotency key.
5. `approval` routes enter the React Approval Queue and optionally trigger an `ntfy.sh` push with HMAC-signed, 30-minute, one-time `/approvals/{token}` action buttons.
6. `escalate` routes create an L2 escalation pack via `GithubIssuesConnector`.
7. Approved or edited resolutions create `kb_docs` with `status='candidate'`, requiring explicit Admin promotion to `active`.
