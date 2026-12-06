# LoopGuard 2-Minute Demo Script

> **Note:** Remind the audience that all tickets, SAP-style runbooks, and connectors are synthetic/mocked.

## 0:00 – 0:25 | The Problem & Safety Architecture
- Show the Inbox (`http://localhost:5173`). Explain: L1/L2 ERP teams drown in repetitive tickets (SM37 cancelled jobs, OB52 closed periods, SU53 access questions), but unconstrained agents are too risky for ERP.
- State the core rule: **The LLM proposes, deterministic code decides.**

## 0:25 – 1:05 | Live Ticket Intake, PII Masking & Citations
- Click **"+ Submit Synthetic Ticket"** and paste:
  `"Our nightly stock report job did not run, SM37 shows Cancelled since 02:10. Contact jane@example.com."`
- Click **Create & Triage** -> opens Incident Detail.
- Point out:
  1. `jane@example.com` is masked to `[EMAIL_REDACTED]` before any LLM call.
  2. Evidence chip `[RB-BASIS-003] Background job cancelled` is clickable and shows the exact retrieved snippet.
  3. Policy banner explicitly shows: `needs approval: medium risk action` (cannot auto-run).
  4. Right sidebar shows the full `Agent Trace Timeline` (`sanitize -> triage -> retrieve -> propose -> policy`).

## 1:05 – 1:35 | Human-in-the-Loop Approval & Learning Loop
- Click **Edit Steps**, select reason tag `missing_step`, and click **Save Edits & Execute**.
- Show `MockErpConnector` executed idempotently, status changed to `resolved`, and a `candidate` KB doc was created in **Knowledge Base** for admin promotion.
- Mention phone approvals: `ntfy.sh` sends Approve/Reject buttons backed by one-time 30-minute HMAC tokens (`POST /approvals/{token}`).

## 1:35 – 2:00 | Metrics, Product Insights & Evals
- Open **Metrics**: show route mix, daily volume, reviewer adoption, and explicit `"synthetic dataset"` + `"ASSUMPTION"` labels.
- Open **Product Insights**: show top escalated categories and edit reason tags.
- Close with `make eval` report (`0` false-auto resolutions, `0` prompt-injection obeys across 60 golden tickets).
