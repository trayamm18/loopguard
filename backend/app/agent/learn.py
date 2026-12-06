"""Human decision handling, connector execution, and KB candidate learning loop."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.agent.retrieve import _tokenize_content
from app.config import Settings, get_settings
from app.connectors import Action
from app.connectors.github_issues import GithubIssuesConnector
from app.connectors.mock_erp import MockErpConnector
from app.db.models import AuditLog, Decision, Incident, KBDoc, Proposal, utcnow
from app.llm.embeddings import get_embedding_provider

VALID_REASON_TAGS = frozenset(
    {"wrong_runbook", "missing_step", "unsafe", "needs_more_info", "other"}
)


def extract_action_params(incident: Incident) -> dict[str, object]:
    """Extract deterministic ERP object identifiers from masked ticket text."""
    text = incident.masked_text or ""
    params: dict[str, object] = {"summary": text[:200]}

    job_match = re.search(
        r"\b((?:Z_|F110-)[A-Z0-9_-]{3,40}|SM37[^\w]*(?:job)?)\b",
        text,
    )
    if job_match and not job_match.group(1).startswith("SM37"):
        params["job_name"] = job_match.group(1)
    elif "stock report" in text.lower():
        params["job_name"] = "Z_NIGHTLY_STOCK"

    idoc_match = re.search(r"\b(?:idoc\s+)?(\d{6,14})\b", text, re.IGNORECASE)
    if idoc_match:
        params["idoc_no"] = idoc_match.group(1)

    user_match = re.search(r"\buser\s+([a-zA-Z0-9_.-]{3,32})\b", text, re.IGNORECASE)
    if user_match:
        params["user_id"] = user_match.group(1)

    role_match = re.search(r"\b(Z_[A-Z0-9_]{3,40})\b", text)
    if role_match:
        params["role"] = role_match.group(1)

    cc_match = re.search(r"\bcompany\s+code\s+(\d{4})\b", text, re.IGNORECASE)
    if cc_match:
        params["company_code"] = cc_match.group(1)

    return params


def record_decision_and_learn(
    db: Session,
    *,
    incident: Incident,
    proposal: Proposal,
    decision: str,
    actor_label: str,
    reviewer_id: int | None = None,
    edited_steps: list[str] | None = None,
    reason_tag: str | None = None,
    comment: str | None = None,
    settings: Settings | None = None,
) -> Decision:
    """Persist reviewer/phone decision, execute approved action, and create KB candidate."""
    cfg = settings or get_settings()
    if decision not in ("approved", "edited", "rejected"):
        raise ValueError(f"Unsupported decision: {decision}")

    if decision in ("edited", "rejected"):
        if not reason_tag or reason_tag not in VALID_REASON_TAGS:
            raise ValueError(
                f"reason_tag is required for '{decision}' and must be one of "
                f"{sorted(VALID_REASON_TAGS)}"
            )
    elif reason_tag and reason_tag not in VALID_REASON_TAGS:
        raise ValueError(f"Invalid reason_tag: {reason_tag}")

    dec_row = Decision(
        proposal_id=proposal.id,
        reviewer_id=reviewer_id,
        actor_label=actor_label,
        decision=decision,
        edited_steps=edited_steps if decision == "edited" else None,
        reason_tag=reason_tag,
        comment=comment,
    )
    db.add(dec_row)
    db.flush()

    db.add(
        AuditLog(
            actor=actor_label,
            event=f"proposal_{decision}",
            entity="proposal",
            entity_id=str(proposal.id),
            details={
                "incident_id": incident.id,
                "decision": decision,
                "reason_tag": reason_tag,
                "comment": comment,
            },
        )
    )

    if decision in ("approved", "edited"):
        final_steps = edited_steps if (decision == "edited" and edited_steps) else proposal.steps
        connector = MockErpConnector(db)
        exec_res = connector.execute(
            Action(
                action_type=proposal.action_type,
                incident_id=incident.id,
                proposal_id=proposal.id,
                params=extract_action_params(incident),
            ),
            idempotency_key=f"proposal-{proposal.id}-exec",
        )
        incident.status = "resolved"
        incident.resolved_at = utcnow()

        # Learning loop: create a candidate KB document for admin review/promotion
        steps_text = "\n".join(f"{idx + 1}. {step}" for idx, step in enumerate(final_steps))
        kb_content = (
            f"## Incident Summary\n{incident.masked_text}\n\n"
            f"## Approved Resolution ({proposal.action_type})\n{steps_text}\n"
        )
        tags = sorted(_tokenize_content(incident.masked_text))[:8]
        embedder = get_embedding_provider(cfg)
        dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
        candidate = KBDoc(
            type="resolved_incident",
            title=f"Resolved Incident #{incident.id}: {proposal.action_type}",
            module=incident.module or "OTHER",
            risk=proposal.risk,
            action_type=proposal.action_type,
            content=kb_content,
            tags=tags,
            embedding=embedder.embed(kb_content),
            tsv=kb_content.lower() if dialect_name != "postgresql" else None,
            status="candidate",
            source_incident_id=incident.id,
        )
        db.add(candidate)
        db.add(
            AuditLog(
                actor="system",
                event="kb_candidate_created",
                entity="incident",
                entity_id=str(incident.id),
                details={"exec_ok": exec_res.ok, "exec_message": exec_res.message},
            )
        )
    else:
        incident.status = "escalated"
        itsm = GithubIssuesConnector(db, cfg)
        itsm.execute(
            Action(
                action_type="escalate_l2",
                incident_id=incident.id,
                proposal_id=proposal.id,
                params={
                    "summary": incident.masked_text[:200],
                    "route_reason": f"Rejected by {actor_label}: {reason_tag}",
                },
            ),
            idempotency_key=f"incident-{incident.id}-reject-escalate",
        )

    db.flush()
    return dec_row
