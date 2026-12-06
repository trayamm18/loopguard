"""Tests for connectors (idempotency), signed one-time phone tokens, and /approvals/{token}."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.connectors import Action
from app.connectors.mock_erp import MockErpConnector
from app.db.models import (
    ApprovalToken,
    AuditLog,
    Decision,
    Incident,
    MockErpObject,
    Proposal,
    utcnow,
)
from app.notify.tokens import (
    InvalidApprovalTokenError,
    consume_approval_token,
    issue_approval_token,
)


def test_mock_erp_connector_idempotency(db_session: Session) -> None:
    connector = MockErpConnector(db_session)
    action = Action(
        action_type="restart_background_job",
        incident_id=42,
        proposal_id=99,
        params={"job_name": "Z_NIGHTLY_STOCK"},
    )

    first = connector.execute(action, idempotency_key="job-42-prop-99")
    second = connector.execute(action, idempotency_key="job-42-prop-99")

    assert first.ok is True
    assert first.duplicate is False
    assert second.ok is True
    assert second.duplicate is True

    obj = (
        db_session.query(MockErpObject)
        .filter(MockErpObject.object_type == "job", MockErpObject.object_key == "Z_NIGHTLY_STOCK")
        .one()
    )
    assert obj.state["restart_count"] == 1


def test_phone_approval_tokens_and_endpoint(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    inc = Incident(
        source="web_form",
        raw_text="Nightly job failed in SM37",
        masked_text="Nightly job failed in SM37",
        status="awaiting_approval",
        module="BASIS",
        priority="P2",
    )
    db_session.add(inc)
    db_session.flush()
    prop = Proposal(
        incident_id=inc.id,
        action_type="restart_background_job",
        risk="medium",
        steps=["Check SM37", "Restart job"],
        user_message="Awaiting approval",
        cited_doc_ids=[],
        rationale="Runbook match",
        llm_confidence=0.85,
        composite_confidence=0.82,
        route="approval",
        route_reason="needs approval: medium risk action",
    )
    db_session.add(prop)
    db_session.commit()

    tok = issue_approval_token(
        db_session,
        proposal_id=prop.id,
        action_hint="approved",
        settings=test_settings,
    )
    db_session.commit()

    # Tampered signature fails
    bad = client.post(f"/approvals/{tok}tampered")
    assert bad.status_code == 400

    # Valid one-time token succeeds
    ok = client.post(f"/approvals/{tok}")
    assert ok.status_code == 200
    body = ok.json()
    assert body["incident_status"] == "resolved"
    assert body["decision"] == "approved"

    # Reusing the same token fails
    reuse = client.post(f"/approvals/{tok}")
    assert reuse.status_code == 400

    # Decision & AuditLog rows written
    dec = db_session.query(Decision).filter(Decision.proposal_id == prop.id).one()
    assert dec.actor_label == "phone:ntfy"
    audits = db_session.query(AuditLog).filter(AuditLog.entity_id == str(prop.id)).all()
    assert any(a.event == "proposal_approved" for a in audits)

    # Expired token rejected
    exp_tok = issue_approval_token(
        db_session,
        proposal_id=prop.id,
        action_hint="approved",
        settings=test_settings,
    )
    row = db_session.query(ApprovalToken).order_by(ApprovalToken.id.desc()).first()
    assert row is not None
    row.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    with pytest.raises(InvalidApprovalTokenError):
        consume_approval_token(db_session, exp_tok, settings=test_settings)
