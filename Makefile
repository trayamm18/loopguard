.PHONY: up down logs migrate seed test lint eval eval-smoke hit-at-k

PYTHON ?= backend/.venv/bin/python
PYTEST ?= backend/.venv/bin/pytest
RUFF ?= backend/.venv/bin/ruff

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && PYTHONPATH=. $(PYTHON) -m seed.seed

test:
	cd backend && PYTHONPATH=. $(PYTEST) -q
	cd frontend && npm test -- --run

lint:
	cd backend && $(RUFF) check . && $(RUFF) format --check .
	cd frontend && npm run lint && npm run typecheck

eval:
	cd backend && PYTHONPATH=. $(PYTHON) -m evals.run_eval

eval-smoke:
	cd backend && PYTHONPATH=. $(PYTEST) tests/test_eval_smoke.py -q

hit-at-k:
	cd backend && PYTHONPATH=. $(PYTHON) -m scripts.hit_at_k
