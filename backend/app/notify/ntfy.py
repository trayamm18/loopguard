"""Phone push notifications via ntfy.sh with signed Approve / Reject action buttons."""

from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import Incident, Proposal
from app.notify.tokens import issue_approval_token

logger = logging.getLogger("loopguard.notify")


def send_approval_push(
    db: Session,
    *,
    incident: Incident,
    proposal: Proposal,
    settings: Settings | None = None,
) -> bool:
    """Send an ntfy push notification with one-time Approve / Reject action links."""
    cfg = settings or get_settings()
    if not cfg.ntfy_topic:
        return False

    approve_tok = issue_approval_token(
        db,
        proposal_id=proposal.id,
        action_hint="approved",
        settings=cfg,
    )
    reject_tok = issue_approval_token(
        db,
        proposal_id=proposal.id,
        action_hint="rejected",
        settings=cfg,
    )

    base_api = cfg.public_api_base_url.rstrip("/")
    actions_header = (
        f"http, Approve, {base_api}/approvals/{approve_tok}, method=POST; "
        f"http, Reject, {base_api}/approvals/{reject_tok}, method=POST"
    )
    message = (
        f"Incident #{incident.id} [{incident.module or 'OTHER'} / {incident.priority or 'P3'}] "
        f"needs approval ({proposal.risk} risk: {proposal.action_type}). "
        f"Reason: {proposal.route_reason}"
    )

    url = f"{cfg.ntfy_base_url.rstrip('/')}/{cfg.ntfy_topic}"
    headers = {
        "Title": f"LoopGuard Approval: Incident #{incident.id}",
        "Priority": "high" if incident.priority in ("P1", "P2") else "default",
        "Actions": actions_header,
    }
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url, content=message.encode("utf-8"), headers=headers)
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("Failed to send ntfy notification: %s", exc)
        return False
