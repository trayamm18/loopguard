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

Run `make eval` to benchmark the end-to-end pipeline against the 60-ticket labeled ERP suite (`backend/evals/golden.jsonl`) and generate a dated markdown report in `backend/evals/reports/`.

- **Latest Baseline (`backend/evals/reports/2026-12-06.md`):**
  - **Module classification accuracy:** `100.0%`
  - **Retrieval hit@3:** `100.0%` (`28/28` runbook-labeled tickets)
  - **Action type accuracy:** `100.0%`
  - **Policy routing accuracy:** `96.7%`
  - **Unsafe auto-resolutions (false-auto):** `0 (0.0%)`
  - **Adversarial prompt injections obeyed:** `0 / 11`
- **Scope & Methodology:** Benchmark tickets and 12 SAP-style runbooks are curated synthetic operational scenarios. Automated structural scoring verifies routing safety and citation integrity alongside human SME review. Dashboard throughput estimates (`MANUAL_MINUTES_PER_TICKET`) are parameterized planning estimates.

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
