"""PostgreSQL job queue consumer (SELECT ... FOR UPDATE SKIP LOCKED) with backoff."""

from __future__ import annotations

import logging
import random
import time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.orchestrator import process_incident
from app.config import Settings, get_settings
from app.db.models import AuditLog, Incident, Job, utcnow
from app.db.session import get_session_factory
from app.llm.client import LLMBudgetExceededError, LLMClient

logger = logging.getLogger("loopguard.worker")


def claim_next_job(db: Session) -> Job | None:
    """Claim one due pending job using FOR UPDATE SKIP LOCKED on PostgreSQL."""
    now = utcnow()
    stmt = (
        select(Job)
        .where(Job.state == "pending", Job.run_after <= now)
        .order_by(Job.run_after.asc(), Job.id.asc())
        .limit(1)
    )
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect_name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    job = db.execute(stmt).scalar_one_or_none()
    if job is None:
        return None
    job.state = "running"
    job.locked_at = now
    db.flush()
    return job


def process_one_job(
    db: Session,
    *,
    llm_client: LLMClient | None = None,
    settings: Settings | None = None,
) -> bool:
    """Claim and execute at most one job. Returns True if a job was claimed."""
    cfg = settings or get_settings()
    job = claim_next_job(db)
    if job is None:
        db.commit()
        return False

    try:
        process_incident(db, job.incident_id, llm_client=llm_client, settings=cfg)
        job.state = "done"
        job.locked_at = None
        job.last_error = None
        db.commit()
        return True
    except LLMBudgetExceededError as exc:
        # Budget exhausted: re-queue cleanly without incrementing failure attempts
        job.state = "pending"
        job.locked_at = None
        job.last_error = str(exc)
        job.run_after = utcnow() + timedelta(minutes=5)
        db.commit()
        logger.warning("AI budget exhausted; incident %s deferred", job.incident_id)
        return True
    except Exception as exc:
        job.attempts += 1
        job.locked_at = None
        job.last_error = str(exc)
        if job.attempts >= cfg.job_max_attempts:
            job.state = "failed"
            incident = db.get(Incident, job.incident_id)
            if incident is not None:
                incident.status = "failed"
            db.add(
                AuditLog(
                    actor="worker",
                    event="job_failed",
                    entity="job",
                    entity_id=str(job.id),
                    details={"incident_id": job.incident_id, "error": str(exc)},
                )
            )
        else:
            backoff_s = min(300.0, (2.0**job.attempts) + random.uniform(0.0, 1.0))
            job.state = "pending"
            job.run_after = utcnow() + timedelta(seconds=backoff_s)
        db.commit()
        logger.exception("Job %s for incident %s failed: %s", job.id, job.incident_id, exc)
        return True


def run_worker_loop() -> None:
    """Blocking worker loop polling the Postgres queue."""
    logging.basicConfig(
        level=logging.INFO,
        format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
    )
    cfg = get_settings()
    factory = get_session_factory()
    client = LLMClient(settings=cfg)
    logger.info("LoopGuard worker started (provider=%s)", cfg.llm_provider)

    while True:
        with factory() as db:
            worked = process_one_job(db, llm_client=client, settings=cfg)
        if not worked:
            time.sleep(cfg.worker_poll_interval_s)


if __name__ == "__main__":
    run_worker_loop()
