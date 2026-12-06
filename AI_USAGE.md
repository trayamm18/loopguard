# Engineering Notes & AI Tooling Log (`AI_USAGE.md`)

Summary of engineering trade-offs, manual verification, and AI-assisted development workflow used while building LoopGuard.

| Area | Automated Scaffolding | Manual Verification & Engineering Refinement |
|---|---|---|
| Architecture & Schema | Generated initial FastAPI, SQLAlchemy 2.0, Alembic, Docker Compose, and React/TS structure. | Added cross-dialect PostgreSQL `pgvector`/`TSVECTOR` + SQLite support (`EmbeddingColumn`), plus strict environment-driven configuration. |
| LLM Gateway & Security | Built `LLMClient` (DB response cache, exponential backoff + jitter, daily budget, schema retry), `pii.py`, and `GeminiProvider`/`OllamaProvider`. | Verified PII regexes preserve SAP document IDs prefixed with `IDoc`/`PO` while redacting emails, phones, SSNs, and long numeric IDs; removed mock providers from runtime. |
| Hybrid Retrieval & Policy | Built Reciprocal Rank Fusion (`retrieve.py`) and deterministic policy engine (`policy.py`). | Calibrated `AUTO_THRESHOLD=0.70` and `MIN_SIM=0.45` on the 60-ticket golden benchmark with `0` false-auto resolutions. |
| Connectors & Mobile Push | Built `MockErpConnector`, live `GithubIssuesConnector`, and one-time HMAC `ntfy` tokens (`tokens.py`). | Tested idempotency keys (`duplicate=True`) and single-use/expiration checks on `/approvals/{token}`. |
| Dashboard & Screenshots | Built React TypeScript enterprise console (`Inbox`, `Systems & Evals`, `Metrics`, `Knowledge Base`, `Product Insights`, `Audit Log`, `Config Audit`, `Settings`). | Verified `tsc --noEmit`, ESLint (0 warnings), Vitest, production Vite build, and headless Chromium visual layout at `1440×960`. |
