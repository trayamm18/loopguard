# ADR-001: Explicit State Machine Over Free-Roaming Agent

- **Status:** Accepted
- **Context:** ERP support tickets often involve financial postings, authorization grants, and background jobs. A free-roaming ReAct loop can enter unbounded tool loops or be hijacked via prompt injection inside ticket text.
- **Decision:** Model the orchestrator (`app/agent/orchestrator.py`) as an explicit, deterministic 8-step state machine (`sanitize -> triage -> retrieve -> propose -> policy -> route -> execute -> learn`), restricting the LLM to structured JSON outputs and read-only tools capped at 4 calls / 30s.
- **Consequences:** Predictable latency, bounded token cost, trivial step-by-step replay via `agent_steps`, and strong isolation against prompt injection.
