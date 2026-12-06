# Deployment Runbook

## 1. Prerequisites
- Docker & Docker Compose v2 (or Python 3.12 + PostgreSQL 16 with `pgvector` + Node 22).
- Free-tier Gemini API key (`GEMINI_API_KEY`) or local Ollama (`LLM_PROVIDER=ollama`) or offline mock (`LLM_PROVIDER=mock`).

## 2. Install & Configure
```bash
cp .env.example .env
# Edit .env: set strong JWT_SECRET, WEBHOOK_SECRET, APPROVAL_TOKEN_SECRET
# Set LLM_PROVIDER, LLM_MODEL, GEMINI_API_KEY (or ollama/mock)
docker compose up -d --build
docker compose exec api python -m seed.seed
```

## 3. Health & Readiness Verification
- `GET http://localhost:8000/health` -> `{"status": "ok", "ai_paused": false}`
- `GET http://localhost:8000/ready` -> `{"status": "ready"}`

## 4. Backup & Restore (PostgreSQL)
```bash
docker compose exec -T db pg_dump -U loopguard loopguard > backup_$(date +%F).sql
# Restore:
cat backup_YYYY-MM-DD.sql | docker compose exec -T db psql -U loopguard loopguard
```

## 5. Rollback Procedure
1. Revert to previous release image/git tag: `git checkout <prev-tag> && docker compose up -d --build`.
2. If an Alembic migration must be reverted: `docker compose exec api alembic downgrade -1`.
3. If auto-resolution must be halted immediately without redeploying: Admin sets `AUTO_THRESHOLD=1.0` in Settings (`PUT /settings`), forcing every proposal into human approval.

## 6. Troubleshooting
- **"AI paused" banner shown:** Daily `LLM_DAILY_BUDGET` reached. Raise `LLM_DAILY_BUDGET` if quota allows, or switch `LLM_PROVIDER=ollama` / `mock`. Queued jobs automatically resume after `run_after` expires.
- **Low retrieval accuracy after changing `EMBED_MODEL` / `EMBED_DIM`:** Trigger `POST /kb/reindex` (or click "Re-index Embeddings" in Knowledge Base).
- **Phone approval returns 400:** Token expired (30-min TTL), already consumed (one-time use), or `APPROVAL_TOKEN_SECRET` rotated.
