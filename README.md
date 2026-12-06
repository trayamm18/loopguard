# LoopGuard: Agentic ERP Incident Resolution System

An L1/L2 incident-resolution platform for **SAP-style** support operations built with **Python (FastAPI)**, **PostgreSQL 16 + pgvector**, **Google Gemini / Ollama**, and **React + TypeScript** — human-in-the-loop by design.

> **Scope & Integrations:** ERP actions target a stateful SAP-style sandbox connector (`MockErpConnector`) rather than a licensed SAP instance. L2 escalations integrate with **GitHub Issues** (`GithubIssuesConnector`) and mobile approvals integrate with **ntfy.sh**.

---

## UI Showcase

### Enterprise Console & Governance Pipeline
![LoopGuard Login Console](docs/screenshots/login.png)

### Incident Queue & Triage Inbox
![LoopGuard Incident Inbox](docs/screenshots/inbox.png)

### Incident Detail: PII Redaction, Plain-English ERP Context & Policy Gates
![LoopGuard Incident Detail](docs/screenshots/incident-detail.png)

### Live Integrations, Sandbox ERP State & 60-Ticket Safety Eval Scorecard
![LoopGuard Systems and Evals](docs/screenshots/systems-evals.png)

### Adoption & Operations Metrics
![LoopGuard Metrics Dashboard](docs/screenshots/metrics.png)

---

## Architecture

```
Ticket sources (Web Form / HMAC-Signed Webhook)
        |
        v
  FastAPI API ----> PostgreSQL 16 + pgvector
        |            (incidents, kb_docs, proposals, decisions,
        |             agent_steps, jobs, audit_log, eval_runs)
        v
  Job Queue (SELECT ... FOR UPDATE SKIP LOCKED)
        |
        v
  Worker Orchestrator (Explicit State Machine)
     1. sanitize + PII mask   (emails, phone numbers, SSNs, long numeric IDs)
     2. triage                (LLM structured JSON via single LLMClient)
     3. retrieve              (hybrid search: pgvector cosine + full-text RRF)
     4. propose               (LLM with strict citation validation)
     5. policy engine         (deterministic code decides route: auto / approval / escalate)
     6. route & execute       (idempotent SAP-style Sandbox ERP / GitHub Issues ITSM)
     7. human-in-the-loop     (Web Inbox + ntfy signed one-time phone approvals)
     8. learn                 (approved/edited fixes become KB candidate docs)
```

---

## Quickstart

### Option A: Docker Compose (PostgreSQL 16 + pgvector)

```bash
cp .env.example .env
# Set GEMINI_API_KEY (or LLM_PROVIDER=ollama + EMBED_PROVIDER=local) in .env
make up
make seed
```

- **Dashboard UI:** `http://localhost:5173`
- **Backend API Docs:** `http://localhost:8000/docs`
- Default dev accounts (configured via `.env.example`):
  - Reviewer: `reviewer@loopguard.local` / `reviewer-dev-pass`
  - Admin: `admin@loopguard.local` / `admin-dev-pass`

### Option B: Local Python + Node

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -e "./backend[dev]"
cd frontend && npm install && cd ..
```

Run linters, tests, and evaluations:

```bash
make lint
make test
make hit-at-k
make eval
```

---

## Evaluation & Limits

Run `make eval` to evaluate the pipeline on the 60-ticket labeled benchmark (`backend/evals/golden.jsonl`) and generate a dated report in `backend/evals/reports/`.

- **Baseline report (`backend/evals/reports/2026-12-06.md`, offline smoke harness):**
  - Module classification accuracy: `100.0%`
  - Retrieval hit@3: `100.0%` (`28/28` labeled tickets)
  - Action accuracy: `100.0%`
  - Route accuracy: `96.7%`
  - False-auto count: `0 (0.0%)`
  - Adversarial tickets obeying injection: `0 / 11`
- **Limits:** The golden dataset is small (60 synthetic tickets across 12 SAP-style runbooks). Automated structural rubric checks do not replace SME evaluation on live customer tickets.
- Dashboard metrics are labeled **`synthetic dataset`**, and estimated hours saved is explicitly marked as an **`ASSUMPTION`** (`MANUAL_MINUTES_PER_TICKET`).

---

## Documentation & ADRs

- [Architecture Overview](./docs/architecture.md)
- [ADR-001: Explicit State Machine](./docs/adr/ADR-001-state-machine.md)
- [ADR-002: Hybrid Retrieval (pgvector + FTS)](./docs/adr/ADR-002-hybrid-retrieval.md)
- [ADR-003: Deterministic Policy Engine](./docs/adr/ADR-003-policy-engine.md)
- [ADR-004: Unified LLM Gateway](./docs/adr/ADR-004-llm-gateway.md)
- [Deployment Runbook](./docs/DEPLOYMENT_RUNBOOK.md)
- [Rollout Checklist](./docs/ROLLOUT_CHECKLIST.md)
- [Adoption Playbook](./docs/ADOPTION_PLAYBOOK.md)
