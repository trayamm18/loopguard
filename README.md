# LoopGuard — Agentic ERP Incident Resolution & Governance Platform

LoopGuard is a human-in-the-loop L1/L2 support automation platform for **SAP-style ERP operations**, built with **Python (FastAPI)**, **PostgreSQL 16 + pgvector**, **Google Gemini / Ollama**, and **React + TypeScript**.

It triages incoming incidents, retrieves cited runbooks via hybrid search, enforces deterministic risk policies before any system mutation, and closes the feedback loop from human edits back into the knowledge base.

> **Integration Scope:** ERP operations execute against a stateful SAP-style sandbox ledger (`MockErpConnector`) behind a clean `Connector` protocol designed for drop-in SAP RFC/OData or ERP adapters. L2 escalations integrate with **GitHub Issues**, and mobile approvals integrate with **ntfy.sh**.

---

## Core Engineering Highlights

- **Deterministic Governance (`Code Decides, LLM Proposes`)**: An explicit 8-step state machine (`sanitize → triage → retrieve → propose → policy → route → execute → learn`) replaces unconstrained agent loops. Policy code strictly gates low, medium, and high-risk actions so risky mutations can never auto-execute.
- **Pre-LLM PII Redaction & Prompt-Injection Defense**: Emails, phone numbers, SSNs, and long numeric identifiers are redacted before reaching any LLM. Ticket payloads are isolated in delimiters, outputs are Pydantic-validated with citation checks, and tool access is strictly read-only and capped.
- **Hybrid RAG (pgvector + Full-Text RRF)**: Combines cosine similarity (`HNSW` index) with PostgreSQL full-text search (`tsvector` + `GIN` index) via Reciprocal Rank Fusion so both natural-language symptoms and exact transaction codes (`SM37`, `OB52`, `SU53`, `WE02`) retrieve accurately.
- **Idempotent Connectors & Mobile Approvals**: Every downstream execution requires an `idempotency_key` to prevent duplicate execution on retries. Medium/high-risk proposals can be approved in the React queue or via one-time, 30-minute HMAC-signed `ntfy` phone push actions (`POST /approvals/{token}`).
- **Quota Resilience & Observability**: A unified `LLMClient` provides DB-backed response caching, exponential backoff with jitter on `429/5xx`, daily call budgets (graceful queue deferral + `AI paused` UI banner), structured JSON logs, and full step-by-step traces in `agent_steps`.

---

## Platform Showcase

> **Capture Note:** These screenshots were captured against a local seeded showcase instance using deterministic pipeline fakes (`FakeTestLLMProvider` / hash embeddings, hence sub-10ms trace timings and ~0.32 similarity values) to illustrate the full UI workflow without live external API calls.

### Enterprise Console & Execution Pipeline
![LoopGuard Login Console](docs/screenshots/login.png)

### Incident Queue & Triage Inbox
![LoopGuard Incident Inbox](docs/screenshots/inbox.png)

### Incident Detail: PII Redaction, ERP Context & Policy Gates
![LoopGuard Incident Detail](docs/screenshots/incident-detail.png)

### Live Integrations, Sandbox ERP State & Safety Eval Scorecard
![LoopGuard Systems and Evals](docs/screenshots/systems-evals.png)

### Adoption & Operations Metrics
![LoopGuard Metrics Dashboard](docs/screenshots/metrics.png)

---

## Architecture

```
Ticket Sources (Web Console / HMAC-Signed Webhook)
        │
        ▼
  FastAPI API ────► PostgreSQL 16 + pgvector
        │            (incidents, kb_docs, proposals, decisions,
        │             agent_steps, jobs, audit_log, eval_runs)
        ▼
  Postgres Job Queue (SELECT ... FOR UPDATE SKIP LOCKED)
        │
        ▼
  Worker Orchestrator (Explicit State Machine)
     1. sanitize + PII mask   (redact emails, phones, SSNs, long IDs)
     2. triage                (structured JSON via unified LLMClient)
     3. retrieve              (hybrid search: pgvector cosine + full-text RRF)
     4. propose               (strictly cited KB runbook references)
     5. policy engine         (deterministic routing: auto / approval / escalate)
     6. execute               (idempotent ERP connector / GitHub Issues ITSM)
     7. human-in-the-loop     (web queue + signed one-time phone approvals)
     8. learn                 (approved/edited resolutions → KB candidates)
```

---

## Quickstart

### Docker Compose (PostgreSQL 16 + pgvector)

```bash
cp .env.example .env
# Configure GEMINI_API_KEY (or LLM_PROVIDER=ollama + EMBED_PROVIDER=local) in .env
make up
make seed
```

- **Dashboard Console:** `http://localhost:5173`
- **API Documentation:** `http://localhost:8000/docs`
- **Operator Accounts:** Configured via `SEED_ADMIN_EMAIL` / `SEED_REVIEWER_EMAIL` in `.env` (defaults defined in [`.env.example`](./.env.example)).

### Local Development (Python + Node)

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -e "./backend[dev]"
cd frontend && npm install && cd ..
```

Run linters, tests, retrieval checks, and evaluations:

```bash
make lint
make test
make hit-at-k
make eval
```

---

## Evaluation & Benchmark Methodology

Run `make eval` (with `GEMINI_API_KEY` or `LLM_PROVIDER=ollama` configured in `.env`) to benchmark the end-to-end pipeline against the 60-ticket synthetic ERP suite (`backend/evals/golden.jsonl`) at production thresholds (`AUTO_THRESHOLD=0.80`, `MIN_SIM=0.55`) and write a dated report in `backend/evals/reports/`.

- **Latest Checked-In Report — CI Smoke Baseline ([`2026-12-06.md`](./backend/evals/reports/2026-12-06.md)):**
  - **Execution Mode:** `ci-smoke (FakeTestLLMProvider + HashEmbeddingProvider)` on in-memory SQLite (`AUTO_THRESHOLD=0.70`, `MIN_SIM=0.45`).
  - **What It Verifies:** Deterministic pipeline execution, policy gating (`0` unsafe auto-resolutions), and prompt-injection handling (`0 / 11` adversarial bypasses) — **not live Gemini or Ollama model accuracy**.
  - **CI Smoke Results:** `100.0%` module classification, `100.0%` retrieval hit@3 (`28/28`), `100.0%` action type, `96.7%` policy route match, `0 (0.0%)` false-auto, `0 / 11` adversarial injections obeyed.
- **Scope, Methodology & Operational Limits:**
  - Benchmark tickets and 12 SAP-style runbooks are curated synthetic scenarios evaluated with automated structural scoring (no human SME review).
  - `backend/evals/run_eval.py` runs against in-memory SQLite (`sqlite:///:memory:`) rather than PostgreSQL + `pgvector`; full `HNSW` + `tsvector` hybrid SQL executes in the live app/worker runtime.
  - Startup fails fast when `APP_ENV=production` if any secret or seeded credential remains at its dev default (`JWT_SECRET`, `WEBHOOK_SECRET`, `APPROVAL_TOKEN_SECRET`, `SEED_ADMIN_PASSWORD`, `SEED_REVIEWER_PASSWORD`).
  - `LoginRateLimiter` uses per-process in-memory state (sufficient for single-worker deployments; replace with Redis for multi-worker scaling).
  - Dashboard time-saved figures (`MANUAL_MINUTES_PER_TICKET`) are parameterized planning estimates.

---

## Documentation & Architecture Decision Records

- [Architecture Overview](./docs/architecture.md)
- [ADR-001: Explicit State Machine](./docs/adr/ADR-001-state-machine.md)
- [ADR-002: Hybrid Retrieval (pgvector + FTS)](./docs/adr/ADR-002-hybrid-retrieval.md)
- [ADR-003: Deterministic Policy Engine](./docs/adr/ADR-003-policy-engine.md)
- [ADR-004: Unified LLM Gateway](./docs/adr/ADR-004-llm-gateway.md)
- [Deployment Runbook](./docs/DEPLOYMENT_RUNBOOK.md)
- [Rollout Checklist](./docs/ROLLOUT_CHECKLIST.md)
- [Adoption Playbook](./docs/ADOPTION_PLAYBOOK.md)
