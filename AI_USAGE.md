# AI Usage Log (`AI_USAGE.md`)

This log records how AI coding assistance was used to build LoopGuard, alongside manual verification and engineering adjustments.

| Area | AI Assistance Used | Manual Verification & Adjustments |
|---|---|---|
| Architecture & Scaffold | Generated initial FastAPI, SQLAlchemy, Alembic, Docker Compose, and React/TS project structure from `SPEC.md`. | Verified cross-dialect SQLite/PostgreSQL compatibility (`EmbeddingColumn` + `with_variant`) and ensured zero hardcoded secrets/models/thresholds. |
| LLM Client & Safety | Drafted `LLMClient` (cache, backoff, daily budget, schema retry), `pii.py`, and `MockLLMProvider`. | Verified PII regexes preserve SAP document identifiers prefixed with `IDoc`/`PO` while masking emails, phones, SSNs, and long numeric IDs; verified prompt-injection defense in `golden.jsonl`. |
| Hybrid Retrieval & Policy | Drafted RRF hybrid search (`retrieve.py`) and deterministic policy engine (`policy.py`). | Calibrated `golden.jsonl` ambiguous ticket routing to match Appendix G (`top_sim < MIN_SIM` -> `approval`), and verified 100% branch coverage in `test_policy.py`. |
| Connectors & Phone Push | Drafted `MockErpConnector`, `GithubIssuesConnector`, and HMAC one-time `tokens.py` / `ntfy.py`. | Tested idempotency keys (`duplicate=True`) and single-use/expiration checks on `/approvals/{token}`. |
| Frontend & Docs | Built React TypeScript pages (`Inbox`, `IncidentDetail`, `Metrics`, `KB`, `Insights`, `Audit`, `ConfigAudit`, `Settings`) and enablement docs. | Verified Vitest suite, TypeScript strict mode (`tsc --noEmit`), ESLint, and production build. |
