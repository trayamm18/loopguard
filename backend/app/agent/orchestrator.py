"""Explicit state-machine orchestrator for processing an incident end-to-end."""

from __future__ import annotations

import contextlib
import logging
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agent.policy import RISK, compute_agreement, compute_composite_confidence, decide_route
from app.agent.propose import run_propose
from app.agent.tools import ToolContext
from app.agent.triage import run_triage
from app.config import Settings, get_settings
from app.connectors import Action
from app.connectors.github_issues import GithubIssuesConnector
from app.connectors.mock_erp import MockErpConnector
from app.db.models import AgentStep, AuditLog, Incident, Proposal, RuntimeSetting, utcnow
from app.llm.client import LLMClient, LLMOutputValidationError, compute_hash
from app.llm.embeddings import EmbeddingProvider
from app.llm.pii import mask_pii
from app.llm.schemas import ProposalOutput, TriageResult
from app.notify.ntfy import send_approval_push

logger = logging.getLogger("loopguard.orchestrator")


@dataclass(frozen=True)
class EffectivePolicyConfig:
    """Policy thresholds combining env defaults and persisted admin overrides."""

    min_sim: float
    auto_threshold: float


def get_effective_policy_config(db: Session, settings: Settings) -> EffectivePolicyConfig:
    """Read admin threshold overrides from runtime_settings if present."""
    min_sim = settings.min_sim
    auto_threshold = settings.auto_threshold
    rows = db.query(RuntimeSetting).all()
    for row in rows:
        if row.key == "MIN_SIM":
            with contextlib.suppress(ValueError):
                min_sim = float(row.value)
        elif row.key == "AUTO_THRESHOLD":
            with contextlib.suppress(ValueError):
                auto_threshold = float(row.value)
    return EffectivePolicyConfig(min_sim=min_sim, auto_threshold=auto_threshold)


def _record_non_llm_step(
    db: Session,
    *,
    incident_id: int,
    step_name: str,
    input_text: str,
    output: dict[str, object],
    error: str | None = None,
) -> None:
    db.add(
        AgentStep(
            incident_id=incident_id,
            step_name=step_name,
            prompt_version=None,
            input_hash=compute_hash(input_text),
            output=output,
            model=None,
            tokens_in=0,
            tokens_out=0,
            latency_ms=0,
            cached=False,
            error=error,
        )
    )
    db.flush()


def _escalate_on_validation_failure(
    db: Session,
    incident: Incident,
    reason: str,
    settings: Settings,
) -> Proposal:
    proposal = Proposal(
        incident_id=incident.id,
        action_type="escalate_l2",
        risk="n/a",
        steps=["Escalate to L2 operator because structured LLM output failed validation."],
        user_message="Your ticket has been escalated to an L2 specialist for review.",
        cited_doc_ids=[],
        rationale=reason,
        llm_confidence=0.0,
        composite_confidence=0.0,
        route="escalate",
        route_reason="needs L2: LLM output validation failed",
    )
    db.add(proposal)
    db.flush()
    incident.status = "escalated"
    GithubIssuesConnector(db, settings).execute(
        Action(
            action_type="escalate_l2",
            incident_id=incident.id,
            proposal_id=proposal.id,
            params={"summary": incident.masked_text[:200], "route_reason": proposal.route_reason},
        ),
        idempotency_key=f"escalate-proposal-{proposal.id}",
    )
    db.add(
        AuditLog(
            actor="system",
            event="incident_escalated_validation_failure",
            entity="incident",
            entity_id=str(incident.id),
            details={"reason": reason},
        )
    )
    db.flush()
    return proposal


def process_incident(
    db: Session,
    incident_id: int,
    *,
    llm_client: LLMClient | None = None,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> Proposal:
    """Run the 8-step LoopGuard state machine on an incident."""
    cfg = settings or get_settings()
    client = llm_client or LLMClient(settings=cfg)
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise ValueError(f"Incident {incident_id} not found")

    # 1. Sanitize + PII mask
    pii_res = mask_pii(incident.raw_text)
    incident.masked_text = pii_res.masked_text
    _record_non_llm_step(
        db,
        incident_id=incident.id,
        step_name="sanitize",
        input_text=incident.raw_text,
        output={"pii_ok": pii_res.ok, "redactions": pii_res.redactions},
    )

    # 2. Triage (LLM structured output)
    try:
        triage, _ = run_triage(
            db=db,
            llm_client=client,
            masked_ticket_text=incident.masked_text,
            incident_id=incident.id,
        )
    except LLMOutputValidationError as exc:
        return _escalate_on_validation_failure(db, incident, str(exc), cfg)

    incident.module = triage.module
    incident.priority = triage.priority
    incident.error_code = triage.error_code
    incident.system = triage.system
    incident.status = "triaged"
    db.flush()

    # 3. Retrieve (hybrid search + optional read-only mock ERP tools, capped)
    tool_ctx = ToolContext(
        db=db,
        max_calls=cfg.tool_max_calls_per_incident,
        max_seconds=cfg.tool_max_seconds_per_incident,
        embedder=embedder,
    )
    module_hint = None if triage.module == "OTHER" else triage.module
    runbook_hits = tool_ctx.search_kb(incident.masked_text, module=module_hint)
    similar_hits = tool_ctx.get_similar_incidents(incident.masked_text)

    extra_context: dict[str, object] = {}
    idoc_match = re.search(r"\bidoc\s+(\d{6,14})\b", incident.masked_text, re.IGNORECASE)
    if idoc_match and tool_ctx.calls_used < tool_ctx.max_calls:
        extra_context["idoc_status"] = tool_ctx.get_idoc_status(idoc_match.group(1))
    job_match = re.search(r"\bjob\s+([A-Z0-9_-]{3,32})\b", incident.masked_text, re.IGNORECASE)
    if job_match and tool_ctx.calls_used < tool_ctx.max_calls:
        extra_context["job_status"] = tool_ctx.get_job_status(job_match.group(1))

    combined_evidence = runbook_hits + similar_hits
    _record_non_llm_step(
        db,
        incident_id=incident.id,
        step_name="retrieve",
        input_text=incident.masked_text,
        output={
            "runbook_count": len(runbook_hits),
            "similar_count": len(similar_hits),
            "top_hits": [
                {"id": d["id"], "doc_code": d.get("doc_code"), "sim": d["similarity"]}
                for d in runbook_hits[:3]
            ],
            "tool_calls_used": tool_ctx.calls_used,
            "extra_context": extra_context,
        },
    )

    # 4. Propose (LLM structured output + citation validation)
    try:
        proposal_out, _ = run_propose(
            db=db,
            llm_client=client,
            triage=triage,
            evidence=combined_evidence,
            masked_ticket_text=incident.masked_text,
            incident_id=incident.id,
        )
    except LLMOutputValidationError as exc:
        return _escalate_on_validation_failure(db, incident, str(exc), cfg)

    # 5. Deterministic Policy Engine
    top_sim = float(runbook_hits[0]["similarity"]) if runbook_hits else 0.0
    agreement = compute_agreement(runbook_hits)
    composite = compute_composite_confidence(
        top1_similarity=top_sim,
        agreement=agreement,
        self_confidence=proposal_out.self_confidence,
    )
    policy_cfg = get_effective_policy_config(db, cfg)
    route, route_reason = decide_route(
        proposal=proposal_out,
        triage=triage,
        top_sim=top_sim,
        composite=composite,
        cfg=policy_cfg,
        pii_ok=pii_res.ok,
    )

    proposal = Proposal(
        incident_id=incident.id,
        action_type=proposal_out.action_type,
        risk=RISK[proposal_out.action_type],
        steps=proposal_out.steps,
        user_message=proposal_out.user_message,
        cited_doc_ids=proposal_out.cited_doc_ids,
        rationale=proposal_out.rationale,
        llm_confidence=proposal_out.self_confidence,
        composite_confidence=composite,
        route=route,
        route_reason=route_reason,
    )
    db.add(proposal)
    incident.status = "proposed"
    db.flush()

    _record_non_llm_step(
        db,
        incident_id=incident.id,
        step_name="policy",
        input_text=f"{proposal_out.action_type}|{top_sim}|{composite}",
        output={
            "route": route,
            "route_reason": route_reason,
            "top_sim": top_sim,
            "agreement": agreement,
            "composite_confidence": composite,
            "min_sim": policy_cfg.min_sim,
            "auto_threshold": policy_cfg.auto_threshold,
        },
    )

    # 6 & 7. Route and Execute
    if route == "auto":
        exec_res = MockErpConnector(db).execute(
            Action(
                action_type=proposal.action_type,
                incident_id=incident.id,
                proposal_id=proposal.id,
                params={"summary": incident.masked_text[:200]},
            ),
            idempotency_key=f"auto-proposal-{proposal.id}",
        )
        incident.status = "auto_resolved"
        incident.resolved_at = utcnow()
        _record_non_llm_step(
            db,
            incident_id=incident.id,
            step_name="execute",
            input_text=f"auto-proposal-{proposal.id}",
            output={"ok": exec_res.ok, "message": exec_res.message},
        )
    elif route == "approval":
        incident.status = "awaiting_approval"
        pushed = send_approval_push(db, incident=incident, proposal=proposal, settings=cfg)
        db.add(
            AuditLog(
                actor="system",
                event="awaiting_approval",
                entity="proposal",
                entity_id=str(proposal.id),
                details={
                    "incident_id": incident.id,
                    "route_reason": route_reason,
                    "ntfy_sent": pushed,
                },
            )
        )
    else:
        incident.status = "escalated"
        exec_res = GithubIssuesConnector(db, cfg).execute(
            Action(
                action_type=proposal.action_type,
                incident_id=incident.id,
                proposal_id=proposal.id,
                params={"summary": incident.masked_text[:200], "route_reason": route_reason},
            ),
            idempotency_key=f"escalate-proposal-{proposal.id}",
        )
        _record_non_llm_step(
            db,
            incident_id=incident.id,
            step_name="execute",
            input_text=f"escalate-proposal-{proposal.id}",
            output={"ok": exec_res.ok, "message": exec_res.message},
        )

    db.flush()
    return proposal


def dry_run_proposal_for_eval(
    *,
    triage: TriageResult,
    proposal_out: ProposalOutput,
    runbook_hits: list[dict[str, object]],
    cfg: Settings,
) -> tuple[str, str, float]:
    """Helper to compute composite confidence and policy route without DB side effects."""
    top_sim = float(runbook_hits[0]["similarity"]) if runbook_hits else 0.0
    agreement = compute_agreement(runbook_hits)
    composite = compute_composite_confidence(
        top1_similarity=top_sim,
        agreement=agreement,
        self_confidence=proposal_out.self_confidence,
    )
    route, reason = decide_route(
        proposal=proposal_out,
        triage=triage,
        top_sim=top_sim,
        composite=composite,
        cfg=cfg,
    )
    return route, reason, composite
