"""Knowledge Base, Metrics, Product Insights, Audit Log, Settings, Eval, Config Audit, Health."""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.retrieve import reindex_kb_docs
from app.config import Settings, get_settings
from app.db.models import (
    AuditLog,
    ConfigAudit,
    ConnectorExecution,
    Decision,
    EvalRun,
    Incident,
    KBDoc,
    MockErpObject,
    Proposal,
    RuntimeSetting,
    User,
)
from app.db.session import get_db
from app.deps import get_current_user, require_admin
from app.llm.client import LLMClient
from app.llm.embeddings import get_embedding_provider

router = APIRouter(tags=["system"])


class KBCreateRequest(BaseModel):
    doc_code: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=255)
    module: str = Field(..., pattern="^(FI|MM|SD|BASIS|SECURITY|OTHER)$")
    risk: str = Field(default="medium", pattern="^(low|medium|high)$")
    action_type: Optional[str] = None
    content: str = Field(..., min_length=10)
    tags: list[str] = Field(default_factory=list)


class KBUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    risk: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    tags: Optional[list[str]] = None


class SettingsUpdateRequest(BaseModel):
    auto_threshold: float = Field(..., ge=0.0, le=1.0)
    min_sim: float = Field(..., ge=0.0, le=1.0)


class ConfigAuditRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=128)
    baseline: dict[str, Any]
    snapshot: dict[str, Any]


@router.get("/kb")
def list_kb(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    module: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    q = db.query(KBDoc)
    if status_filter:
        q = q.filter(KBDoc.status == status_filter)
    if module:
        q = q.filter(KBDoc.module == module)
    docs = q.order_by(KBDoc.status.asc(), KBDoc.id.asc()).all()
    return {
        "items": [
            {
                "id": d.id,
                "doc_code": d.doc_code,
                "type": d.type,
                "title": d.title,
                "module": d.module,
                "risk": d.risk,
                "action_type": d.action_type,
                "content": d.content,
                "tags": d.tags,
                "status": d.status,
                "source_incident_id": d.source_incident_id,
                "updated_at": d.updated_at.isoformat(),
            }
            for d in docs
        ]
    }


@router.post("/kb", status_code=status.HTTP_201_CREATED)
def create_kb_doc(
    body: KBCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    embedder = get_embedding_provider(settings)
    full_text = f"{body.title}\n{' '.join(body.tags)}\n{body.content}"
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
    doc = KBDoc(
        doc_code=body.doc_code,
        type="runbook",
        title=body.title,
        module=body.module,
        risk=body.risk,
        action_type=body.action_type,
        content=body.content,
        tags=body.tags,
        embedding=embedder.embed(full_text),
        tsv=full_text.lower() if dialect_name != "postgresql" else None,
        status="active",
    )
    db.add(doc)
    db.flush()
    db.add(
        AuditLog(
            actor=admin.email,
            event="kb_created",
            entity="kb_doc",
            entity_id=str(doc.id),
            details={"title": doc.title, "module": doc.module},
        )
    )
    db.commit()
    return {"id": doc.id, "title": doc.title, "status": doc.status}


@router.patch("/kb/{doc_id}")
def update_kb_doc(
    doc_id: int,
    body: KBUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, Any]:
    doc = db.get(KBDoc, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KB document not found")
    if body.title is not None:
        doc.title = body.title
    if body.content is not None:
        doc.content = body.content
    if body.risk is not None:
        doc.risk = body.risk
    if body.tags is not None:
        doc.tags = body.tags
    db.add(
        AuditLog(
            actor=admin.email,
            event="kb_updated",
            entity="kb_doc",
            entity_id=str(doc.id),
            details={"title": doc.title},
        )
    )
    db.commit()
    return {"id": doc.id, "title": doc.title, "status": doc.status}


@router.post("/kb/reindex")
def reindex_kb(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    count = reindex_kb_docs(db, settings=settings)
    db.add(
        AuditLog(
            actor=admin.email,
            event="kb_reindexed",
            entity="kb_doc",
            entity_id="all",
            details={"count": count},
        )
    )
    db.commit()
    return {"reindexed": count}


@router.post("/kb/{doc_id}/promote")
def promote_kb_doc(
    doc_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    doc = db.get(KBDoc, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KB document not found")
    doc.status = "active"
    embedder = get_embedding_provider(settings)
    full_text = f"{doc.title}\n{' '.join(doc.tags or [])}\n{doc.content}"
    doc.embedding = embedder.embed(full_text)
    db.add(
        AuditLog(
            actor=admin.email,
            event="kb_promoted",
            entity="kb_doc",
            entity_id=str(doc.id),
            details={"title": doc.title},
        )
    )
    db.commit()
    return {"id": doc.id, "status": doc.status}


@router.get("/metrics/summary")
def metrics_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    incidents = db.query(Incident).all()
    proposals = db.query(Proposal).all()
    decisions = db.query(Decision).all()

    total = len(incidents)
    auto_resolved = sum(1 for i in incidents if i.status == "auto_resolved")
    escalated = sum(1 for i in incidents if i.status == "escalated")
    awaiting_approval = sum(1 for i in incidents if i.status == "awaiting_approval")
    resolved_human = sum(1 for i in incidents if i.status == "resolved")

    needing_approval = sum(1 for p in proposals if p.route == "approval")
    approved_as_is = sum(1 for d in decisions if d.decision == "approved")
    edited = sum(1 for d in decisions if d.decision == "edited")
    rejected = sum(1 for d in decisions if d.decision == "rejected")

    triage_latencies: list[float] = []
    resolution_minutes: list[float] = []
    for inc in incidents:
        if inc.proposals:
            delta_triage = (inc.proposals[0].created_at - inc.created_at).total_seconds()
            if delta_triage >= 0:
                triage_latencies.append(delta_triage)
        if inc.resolved_at:
            delta_res = (inc.resolved_at - inc.created_at).total_seconds() / 60.0
            if delta_res >= 0:
                resolution_minutes.append(delta_res)

    daily_by_route: dict[str, dict[str, int]] = defaultdict(
        lambda: {"auto": 0, "approval": 0, "escalate": 0}
    )
    for prop in proposals:
        day = prop.created_at.strftime("%Y-%m-%d")
        if prop.route in ("auto", "approval", "escalate"):
            daily_by_route[day][prop.route] += 1

    active_reviewers_by_day: dict[str, set[str]] = defaultdict(set)
    decisions_by_day: Counter[str] = Counter()
    for dec in decisions:
        day = dec.decided_at.strftime("%Y-%m-%d")
        active_reviewers_by_day[day].add(dec.actor_label)
        decisions_by_day[day] += 1

    route_mix = Counter(p.route for p in proposals)
    escalated_by_module = Counter(
        (i.module or "OTHER") for i in incidents if i.status == "escalated"
    )

    budget_status = LLMClient(settings=settings).get_budget_status(db)
    est_hours_saved = round((auto_resolved * settings.manual_minutes_per_ticket) / 60.0, 2)

    return {
        "dataset_label": "synthetic dataset",
        "total_incidents": total,
        "auto_resolved": auto_resolved,
        "resolved_human": resolved_human,
        "awaiting_approval": awaiting_approval,
        "escalated": escalated,
        "needing_approval": needing_approval,
        "auto_resolution_rate": round(auto_resolved / total, 4) if total else 0.0,
        "human_approval_rate": round(approved_as_is / needing_approval, 4)
        if needing_approval
        else 0.0,
        "edit_rate": round(edited / needing_approval, 4) if needing_approval else 0.0,
        "reject_rate": round(rejected / needing_approval, 4) if needing_approval else 0.0,
        "escalation_rate": round(escalated / total, 4) if total else 0.0,
        "median_triage_seconds": round(median(triage_latencies), 2) if triage_latencies else 0.0,
        "median_resolution_minutes": round(median(resolution_minutes), 2)
        if resolution_minutes
        else 0.0,
        "estimated_hours_saved": est_hours_saved,
        "hours_saved_assumption": {
            "manual_minutes_per_ticket": settings.manual_minutes_per_ticket,
            "is_assumption": True,
        },
        "route_mix": dict(route_mix),
        "daily_volume_by_route": [
            {"date": day, **counts} for day, counts in sorted(daily_by_route.items())
        ],
        "reviewer_adoption": [
            {
                "date": day,
                "active_reviewers": len(active_reviewers_by_day[day]),
                "decisions": decisions_by_day[day],
            }
            for day in sorted(decisions_by_day)
        ],
        "top_escalated_categories": [
            {"module": mod, "count": cnt} for mod, cnt in escalated_by_module.most_common(6)
        ],
        "ai_status": budget_status,
    }


@router.get("/insights")
def product_insights(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    incidents = db.query(Incident).all()
    decisions = db.query(Decision).all()
    docs_by_id = {d.id: d for d in db.query(KBDoc).all()}

    escalated_categories = Counter(
        (i.module or "OTHER") for i in incidents if i.status == "escalated"
    )
    reason_tags = Counter(d.reason_tag for d in decisions if d.reason_tag)
    edited_runbooks: Counter[str] = Counter()
    for dec in decisions:
        if dec.decision in ("edited", "rejected") and dec.proposal:
            for doc_id in dec.proposal.cited_doc_ids or []:
                doc = docs_by_id.get(int(doc_id))
                label = f"{doc.doc_code or doc.id}: {doc.title}" if doc else f"Doc #{doc_id}"
                edited_runbooks[label] += 1

    candidate_count = sum(1 for d in docs_by_id.values() if d.status == "candidate")

    return {
        "dataset_label": "synthetic dataset",
        "top_escalated_categories": [
            {"category": k, "count": v} for k, v in escalated_categories.most_common(10)
        ],
        "most_edited_runbooks": [
            {"runbook": k, "count": v} for k, v in edited_runbooks.most_common(10)
        ],
        "top_reason_tags": [{"reason_tag": k, "count": v} for k, v in reason_tags.most_common(10)],
        "candidate_kb_docs_pending": candidate_count,
    }


@router.get("/audit")
def get_audit_log(
    event: Optional[str] = Query(default=None),
    actor: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    q = db.query(AuditLog)
    if event:
        q = q.filter(AuditLog.event == event)
    if actor:
        q = q.filter(AuditLog.actor == actor)
    rows = q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "actor": r.actor,
                "event": r.event,
                "entity": r.entity,
                "entity_id": r.entity_id,
                "details": r.details,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/settings")
def get_runtime_settings(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    rows = {r.key: r.value for r in db.query(RuntimeSetting).all()}
    return {
        "auto_threshold": float(rows.get("AUTO_THRESHOLD", settings.auto_threshold)),
        "min_sim": float(rows.get("MIN_SIM", settings.min_sim)),
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "llm_daily_budget": settings.llm_daily_budget,
        "embed_provider": settings.embed_provider,
        "embed_dim": settings.embed_dim,
    }


@router.put("/settings")
def update_runtime_settings(
    body: SettingsUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, Any]:
    for key, val in [("AUTO_THRESHOLD", str(body.auto_threshold)), ("MIN_SIM", str(body.min_sim))]:
        existing = db.get(RuntimeSetting, key)
        if existing is None:
            db.add(RuntimeSetting(key=key, value=val))
        else:
            existing.value = val
    db.add(
        AuditLog(
            actor=admin.email,
            event="settings_updated",
            entity="runtime_settings",
            entity_id="policy_thresholds",
            details={"auto_threshold": body.auto_threshold, "min_sim": body.min_sim},
        )
    )
    db.commit()
    return {"auto_threshold": body.auto_threshold, "min_sim": body.min_sim}


@router.post("/eval/run")
def run_eval_endpoint(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    from evals.run_eval import execute_eval_suite

    report = execute_eval_suite(db=db, settings=settings, write_report_file=True)
    db.add(
        AuditLog(
            actor=admin.email,
            event="eval_run_triggered",
            entity="eval_run",
            entity_id=str(report["eval_run_id"]),
            details=report["metrics"],
        )
    )
    db.commit()
    return report


@router.get("/eval/runs")
def list_eval_runs(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    runs = db.query(EvalRun).order_by(EvalRun.created_at.desc(), EvalRun.id.desc()).limit(20).all()
    return {
        "items": [
            {
                "id": r.id,
                "git_sha": r.git_sha,
                "dataset_version": r.dataset_version,
                "metrics": r.metrics,
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ]
    }


@router.get("/erp/state")
def get_erp_state(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return live simulated SAP-style ERP objects and idempotent connector executions."""
    objects = (
        db.query(MockErpObject)
        .order_by(MockErpObject.object_type.asc(), MockErpObject.object_key.asc())
        .all()
    )
    executions = (
        db.query(ConnectorExecution)
        .order_by(ConnectorExecution.created_at.desc(), ConnectorExecution.id.desc())
        .limit(50)
        .all()
    )
    return {
        "connector_mode": "SAP-style Sandbox ERP Connector + GitHub Issues ITSM",
        "objects": [
            {
                "id": obj.id,
                "object_type": obj.object_type,
                "object_key": obj.object_key,
                "state": obj.state,
                "updated_at": obj.updated_at.isoformat(),
            }
            for obj in objects
        ],
        "executions": [
            {
                "id": ex.id,
                "idempotency_key": ex.idempotency_key,
                "connector_name": ex.connector_name,
                "action_type": ex.action_type,
                "status": ex.status,
                "result": ex.result,
                "created_at": ex.created_at.isoformat(),
            }
            for ex in executions
        ],
    }


@router.post("/config-audit", status_code=status.HTTP_201_CREATED)
def run_config_audit(
    body: ConfigAuditRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Phase 10 deterministic config drift audit with plain-language explanation."""
    findings: list[dict[str, Any]] = []
    forbidden_keys = {"sap_all", "debug_bypass", "allow_unsigned_webhooks"}

    for key, base_val in body.baseline.items():
        if key.lower() in forbidden_keys:
            continue
        if key not in body.snapshot:
            findings.append({"key": key, "type": "missing", "expected": base_val, "actual": None})
        elif body.snapshot[key] != base_val:
            findings.append(
                {"key": key, "type": "drift", "expected": base_val, "actual": body.snapshot[key]}
            )

    for key, snap_val in body.snapshot.items():
        if key.lower() in forbidden_keys and bool(snap_val):
            findings.append(
                {"key": key, "type": "forbidden_value", "expected": False, "actual": snap_val}
            )
        elif key not in body.baseline:
            findings.append(
                {"key": key, "type": "unexpected_key", "expected": None, "actual": snap_val}
            )

    if not findings:
        explanation = "No configuration drift or forbidden settings detected against baseline."
    else:
        parts = [
            f"{f['type']} on '{f['key']}' (expected={f['expected']}, actual={f['actual']})"
            for f in findings
        ]
        explanation = "Detected " + "; ".join(parts) + "."

    audit_row = ConfigAudit(
        name=body.name,
        baseline_json=body.baseline,
        snapshot_json=body.snapshot,
        findings_json=findings,
        explanation=explanation,
        status="awaiting_approval" if findings else "clean",
    )
    db.add(audit_row)
    db.flush()
    db.add(
        AuditLog(
            actor=user.email,
            event="config_audit_completed",
            entity="config_audit",
            entity_id=str(audit_row.id),
            details={"findings_count": len(findings), "status": audit_row.status},
        )
    )
    db.commit()
    return {
        "id": audit_row.id,
        "name": audit_row.name,
        "findings": findings,
        "explanation": explanation,
        "status": audit_row.status,
    }


@router.get("/config-audit")
def list_config_audits(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    rows = db.query(ConfigAudit).order_by(ConfigAudit.id.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "findings": r.findings_json,
                "explanation": r.explanation,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/integrations/status")
def integrations_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Report real live configuration/health status of external integrations."""
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    llm_ok = (
        bool(settings.gemini_api_key)
        if settings.llm_provider == "gemini"
        else bool(settings.ollama_base_url)
    )
    embed_ok = bool(settings.gemini_api_key) if settings.embed_provider == "gemini" else True
    github_ok = bool(settings.github_token and settings.github_repo)
    ntfy_ok = bool(settings.ntfy_topic)
    budget = LLMClient(settings=settings).get_budget_status(db)

    return {
        "database": {"connected": True, "dialect": dialect},
        "llm": {
            "provider": settings.llm_provider,
            "model": settings.llm_model
            if settings.llm_provider == "gemini"
            else settings.ollama_model,
            "configured": llm_ok,
            "budget": budget,
        },
        "embeddings": {
            "provider": settings.embed_provider,
            "model": settings.embed_model,
            "dim": settings.embed_dim,
            "configured": embed_ok,
        },
        "github_itsm": {
            "configured": github_ok,
            "repo": settings.github_repo or None,
        },
        "ntfy_push": {
            "configured": ntfy_ok,
            "base_url": settings.ntfy_base_url,
            "public_api_base_url": settings.public_api_base_url,
        },
        "worker": {
            "embedded_worker": settings.embedded_worker,
        },
    }


@router.post("/integrations/ntfy/test")
def test_ntfy_push(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Send a real test push notification to the configured ntfy topic."""
    if not settings.ntfy_topic:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="NTFY_TOPIC is not configured in .env",
        )
    url = f"{settings.ntfy_base_url.rstrip('/')}/{settings.ntfy_topic}"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(
                url,
                content=b"LoopGuard live integration test: phone approvals are connected.",
                headers={"Title": "LoopGuard Test Notification", "Priority": "default"},
            )
            resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send ntfy notification: {exc}",
        ) from exc

    db.add(
        AuditLog(
            actor=admin.email,
            event="ntfy_test_sent",
            entity="integration",
            entity_id="ntfy",
            details={"base_url": settings.ntfy_base_url},
        )
    )
    db.commit()
    return {"ok": True, "message": "Test notification sent to ntfy."}


@router.get("/health")
def health(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    budget = LLMClient(settings=settings).get_budget_status(db)
    llm_configured = (
        bool(settings.gemini_api_key)
        if settings.llm_provider == "gemini"
        else bool(settings.ollama_base_url)
    )
    return {
        "status": "ok",
        "ai_paused": budget["paused"],
        "llm_provider": settings.llm_provider,
        "llm_configured": llm_configured,
    }


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database not ready: {exc}",
        ) from exc
    return {"status": "ready"}
