# LoopGuard 2-Minute Walkthrough Script

> **Scope Note:** ERP write actions execute against the **SAP-style Sandbox ERP connector** (`MockErpConnector`). AI triage (`Gemini` / `Ollama`), embeddings, `GitHub Issues` L2 escalations, and `ntfy` mobile push notifications run live when configured in `.env`.

## 0:00 – 0:25 | The Problem & Safety Architecture
- Open the **Incident Queue** (`Inbox`). Explain: L1/L2 ERP teams handle repetitive operational tickets (`SM37` cancelled jobs, `OB52` closed periods, `SU53` authorization checks), where an unconstrained LLM agent is too risky.
- Core architectural principle: **The LLM proposes, deterministic Python code decides.**

## 0:25 – 1:05 | Live Ticket Intake, PII Masking & Citations
- Click **"+ New Support Ticket"**, pick Template #2 (or paste an incident with an email/phone number), and submit.
- Open the incident to highlight:
  1. Email and phone numbers are masked (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`) before any LLM call.
  2. The **5-Stage Governance Pipeline** bar (`PII Mask -> AI Triage -> Hybrid RAG -> Policy Gate -> Execute / Queue`).
  3. Plain-English ERP context badges (`SM37 = Background Batch Job Monitor`) and clickable **Evidence Citations** (`[RB-BASIS-003]`).
  4. The **Policy Gate Breakdown** showing why medium-risk actions cannot auto-execute.
  5. The **Agent Trace Timeline** on the right (latency, model, tokens, cache status).

## 1:05 – 1:35 | Human-in-the-Loop Approval & Learning Loop
- Click **Edit Steps**, choose a `reason_tag` (e.g., `missing_step`), and click **Save Edits & Execute** (or approve from mobile via the `ntfy` one-time HMAC link `POST /approvals/{token}`).
- Open **Systems & Evals** to show the sandbox ERP object state updated (`Z_NIGHTLY_STOCK` -> `Finished`) and the idempotent execution record (`idempotency_key`).
- Show the new `candidate` article in **Knowledge Base** awaiting admin promotion.

## 1:35 – 2:00 | Metrics, Product Insights & Safety Evals
- Open **Metrics** to show route mix, daily volume, reviewer adoption, and the explicit `ASSUMPTION` label on hours saved.
- Open **Systems & Evals** to show the 60-ticket safety benchmark (`0` false-auto resolutions, `0/11` prompt-injection bypasses).
