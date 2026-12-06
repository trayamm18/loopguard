"""Incidents, webhooks, human decisions, and phone token approvals router."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.learn import VALID_REASON_TAGS, record_decision_and_learn
from app.agent.orchestrator import process_incident
from app.config import Settings, get_settings
from app.db.models import (
    AuditLog,
    ConnectorExecution,
    Incident,
    Job,
    KBDoc,
    Proposal,
    User,
)
from app.db.session import get_db
from app.deps import get_current_user
from app.llm.client import LLMBudgetExceededError
from app.llm.pii import mask_pii
from app.notify.tokens import InvalidApprovalTokenError, consume_approval_token

router = APIRouter(tags=["incidents"])


class CreateIncidentRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=10_000)
    source: str = Field(default="web_form", max_length=64)
    external_id: Optional[str] = Field(default=None, max_length=255)
    process_sync: bool = False


class DecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|edited|rejected)$")
    edited_steps: Optional[list[str]] = None
    reason_tag: Optional[str] = None
    comment: Optional[str] = Field(default=None, max_length=2000)


class PhoneApprovalBody(BaseModel):
    decision: Optional[str] = Field(default=None, pattern="^(approved|rejected)$")
    reason_tag: Optional[str] = None
    comment: Optional[str] = None


def _serialize_proposal(prop: Proposal, evidence_map: dict[int, KBDoc]) -> dict[str, Any]:
    citations = []
    for doc_id in prop.cited_doc_ids or []:
        doc = evidence_map.get(int(doc_id))
        if doc is not None:
            citations.append(
                {
                    "id": doc.id,
                    "doc_code": doc.doc_code,
                    "title": doc.title,
                    "module": doc.module,
                    "risk": doc.risk,
                    "snippet": doc.content[:320],
                }
            )
    return {
        "id": prop.id,
        "action_type": prop.action_type,
        "risk": prop.risk,
        "steps": prop.steps,
        "user_message": prop.user_message,
        "cited_doc_ids": prop.cited_doc_ids,
        "citations": citations,
        "rationale": prop.rationale,
        "llm_confidence": prop.llm_confidence,
        "composite_confidence": prop.composite_confidence,
        "route": prop.route,
        "route_reason": prop.route_reason,
        "created_at": prop.created_at.isoformat(),
        "decisions": [
            {
                "id": d.id,
                "actor_label": d.actor_label,
                "decision": d.decision,
                "edited_steps": d.edited_steps,
                "reason_tag": d.reason_tag,
                "comment": d.comment,
                "decided_at": d.decided_at.isoformat(),
            }
            for d in prop.decisions
        ],
    }


def _serialize_incident_summary(inc: Incident) -> dict[str, Any]:
    latest = inc.proposals[-1] if inc.proposals else None
    return {
        "id": inc.id,
        "source": inc.source,
        "external_id": inc.external_id,
        "masked_text": inc.masked_text,
        "status": inc.status,
        "module": inc.module,
        "priority": inc.priority,
        "error_code": inc.error_code,
        "system": inc.system,
        "created_at": inc.created_at.isoformat(),
        "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        "latest_route": latest.route if latest else None,
        "latest_route_reason": latest.route_reason if latest else None,
        "latest_action_type": latest.action_type if latest else None,
        "latest_risk": latest.risk if latest else None,
        "composite_confidence": latest.composite_confidence if latest else None,
    }


def _create_or_dedupe_incident(
    db: Session,
    *,
    raw_text: str,
    source: str,
    external_id: str | None,
    actor: str,
    process_sync: bool,
    settings: Settings,
) -> tuple[Incident, bool]:
    if external_id:
        existing = db.query(Incident).filter(Incident.external_id == external_id).one_or_none()
        if existing is not None:
            return existing, True

    masked = mask_pii(raw_text)
    incident = Incident(
        source=source,
        external_id=external_id,
        raw_text=raw_text,
        masked_text=masked.masked_text,
        status="new",
    )
    db.add(incident)
    db.flush()

    db.add(
        AuditLog(
            actor=actor,
            event="incident_created",
            entity="incident",
            entity_id=str(incident.id),
            details={"source": source, "external_id": external_id},
        )
    )

    if process_sync:
        try:
            process_incident(db, incident.id, settings=settings)
            db.add(Job(incident_id=incident.id, kind="process_incident", state="done", attempts=1))
        except LLMBudgetExceededError:
            db.add(Job(incident_id=incident.id, kind="process_incident", state="pending"))
    else:
        db.add(Job(incident_id=incident.id, kind="process_incident", state="pending"))

    db.commit()
    db.refresh(incident)
    return incident, False


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
def create_incident(
    body: CreateIncidentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    incident, duplicate = _create_or_dedupe_incident(
        db,
        raw_text=body.text,
        source=body.source,
        external_id=body.external_id,
        actor=user.email,
        process_sync=body.process_sync,
        settings=settings,
    )
    return {**_serialize_incident_summary(incident), "deduplicated": duplicate}


@router.post("/webhooks/ticket", status_code=status.HTTP_202_ACCEPTED)
async def webhook_intake(
    request: Request,
    x_loopguard_signature: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    raw_body = await request.body()
    if not x_loopguard_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-LoopGuard-Signature header",
        )
    expected = (
        "sha256="
        + hmac.new(
            settings.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
    )
    if not hmac.compare_digest(x_loopguard_signature, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    payload = await request.json()
    text_val = str(payload.get("text", "")).strip()
    external_id = payload.get("external_id")
    if not text_val or not external_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Webhook payload must include 'external_id' and 'text'",
        )

    incident, duplicate = _create_or_dedupe_incident(
        db,
        raw_text=text_val,
        source=str(payload.get("source", "webhook")),
        external_id=str(external_id),
        actor="webhook",
        process_sync=bool(payload.get("process_sync", False)),
        settings=settings,
    )
    return {
        "incident_id": incident.id,
        "status": incident.status,
        "deduplicated": duplicate,
    }


@router.get("/incidents")
def list_incidents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    module: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    q = db.query(Incident)
    if status_filter:
        q = q.filter(Incident.status == status_filter)
    if module:
        q = q.filter(Incident.module == module)
    if priority:
        q = q.filter(Incident.priority == priority)
    items = q.order_by(Incident.created_at.desc(), Incident.id.desc()).limit(limit).all()
    return {"items": [_serialize_incident_summary(inc) for inc in items], "total": len(items)}


@router.get("/incidents/{incident_id}")
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    all_doc_ids: set[int] = set()
    idempotency_keys: list[str] = []
    for prop in inc.proposals:
        all_doc_ids.update(int(x) for x in (prop.cited_doc_ids or []))
        idempotency_keys.extend(
            [
                f"auto-proposal-{prop.id}",
                f"proposal-{prop.id}-exec",
                f"escalate-proposal-{prop.id}",
                f"incident-{inc.id}-reject-escalate",
            ]
        )
    evidence_map: dict[int, KBDoc] = {}
    if all_doc_ids:
        for doc in db.query(KBDoc).filter(KBDoc.id.in_(all_doc_ids)).all():
            evidence_map[doc.id] = doc

    executions: list[dict[str, Any]] = []
    if idempotency_keys:
        exec_rows = (
            db.query(ConnectorExecution)
            .filter(ConnectorExecution.idempotency_key.in_(idempotency_keys))
            .order_by(ConnectorExecution.id.asc())
            .all()
        )
        executions = [
            {
                "id": ex.id,
                "idempotency_key": ex.idempotency_key,
                "connector_name": ex.connector_name,
                "action_type": ex.action_type,
                "status": ex.status,
                "result": ex.result,
                "created_at": ex.created_at.isoformat(),
            }
            for ex in exec_rows
        ]

    return {
        **_serialize_incident_summary(inc),
        "proposals": [_serialize_proposal(p, evidence_map) for p in inc.proposals],
        "executions": executions,
        "agent_steps": [
            {
                "id": s.id,
                "step_name": s.step_name,
                "prompt_version": s.prompt_version,
                "input_hash": s.input_hash,
                "output": s.output,
                "model": s.model,
                "tokens_in": s.tokens_in,
                "tokens_out": s.tokens_out,
                "latency_ms": s.latency_ms,
                "cached": s.cached,
                "error": s.error,
                "created_at": s.created_at.isoformat()
                if isinstance(s.created_at, datetime)
                else str(s.created_at),
            }
            for s in inc.agent_steps
        ],
    }


@router.post("/incidents/{incident_id}/decision")
def submit_decision(
    incident_id: int,
    body: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if not inc.proposals:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incident has no proposal to decide on",
        )
    latest = inc.proposals[-1]
    if body.decision in ("edited", "rejected") and (
        not body.reason_tag or body.reason_tag not in VALID_REASON_TAGS
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"reason_tag is required for edit/reject: {sorted(VALID_REASON_TAGS)}",
        )
    if body.decision == "edited" and not body.edited_steps:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="edited_steps is required when decision is 'edited'",
        )

    try:
        dec = record_decision_and_learn(
            db,
            incident=inc,
            proposal=latest,
            decision=body.decision,
            actor_label=user.email,
            reviewer_id=user.id,
            edited_steps=body.edited_steps,
            reason_tag=body.reason_tag,
            comment=body.comment,
            settings=settings,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    db.commit()
    return {
        "decision_id": dec.id,
        "incident_id": inc.id,
        "incident_status": inc.status,
        "decision": dec.decision,
    }


@router.post("/approvals/{token}")
def phone_approval(
    token: str,
    body: Optional[PhoneApprovalBody] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """One-time signed phone approval endpoint (e.g. triggered from ntfy action button)."""
    try:
        tok_row = consume_approval_token(db, token, settings=settings)
    except InvalidApprovalTokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    proposal = db.get(Proposal, tok_row.proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    inc = db.get(Incident, proposal.incident_id)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    chosen_decision = (
        (body.decision if body and body.decision else None) or tok_row.action_hint or "approved"
    )
    reason_tag = body.reason_tag if body else None
    if chosen_decision == "rejected" and not reason_tag:
        reason_tag = "other"

    dec = record_decision_and_learn(
        db,
        incident=inc,
        proposal=proposal,
        decision=chosen_decision,
        actor_label="phone:ntfy",
        reviewer_id=None,
        reason_tag=reason_tag,
        comment=(body.comment if body else None) or "Submitted via signed phone approval link",
        settings=settings,
    )
    db.commit()
    return {
        "ok": True,
        "decision_id": dec.id,
        "proposal_id": proposal.id,
        "incident_id": inc.id,
        "incident_status": inc.status,
        "decision": dec.decision,
    }
