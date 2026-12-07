"""End-to-end API, auth/RBAC, webhook idempotency, worker queue, and KB promotion tests."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import KBDoc
from app.llm.client import LLMClient
from app.worker import process_one_job
from tests.fakes import FakeTestLLMProvider


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def test_health_ready_and_rbac(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    assert client.get("/incidents").status_code == 401

    reviewer_tok = _login(client, "reviewer@loopguard.local", "reviewer-pass")
    # Reviewer cannot access admin-only settings
    r = client.get("/settings", headers={"Authorization": f"Bearer {reviewer_tok}"})
    assert r.status_code == 403

    admin_tok = _login(client, "admin@loopguard.local", "admin-pass")
    r_ok = client.get("/settings", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_ok.status_code == 200


def test_webhook_hmac_and_idempotency_plus_worker_and_learning_loop(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    payload = {
        "external_id": "ITSM-9001",
        "source": "email",
        "text": "Our nightly stock report job did not run, SM37 shows Cancelled since 02:10.",
    }
    raw_body = json.dumps(payload).encode("utf-8")
    sig = (
        "sha256="
        + hmac.new(
            test_settings.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
    )

    # Bad signature rejected
    bad = client.post(
        "/webhooks/ticket",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-LoopGuard-Signature": "sha256=bad"},
    )
    assert bad.status_code == 401

    # Valid webhook creates incident + job
    res1 = client.post(
        "/webhooks/ticket",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-LoopGuard-Signature": sig},
    )
    assert res1.status_code == 202
    inc_id = res1.json()["incident_id"]
    assert res1.json()["deduplicated"] is False

    # Duplicate external_id deduplicates
    res2 = client.post(
        "/webhooks/ticket",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-LoopGuard-Signature": sig},
    )
    assert res2.status_code == 202
    assert res2.json()["incident_id"] == inc_id
    assert res2.json()["deduplicated"] is True

    # Worker claims and processes job
    worked = process_one_job(
        db_session,
        llm_client=LLMClient(settings=test_settings, provider=FakeTestLLMProvider()),
        settings=test_settings,
    )
    assert worked is True

    reviewer_tok = _login(client, "reviewer@loopguard.local", "reviewer-pass")
    detail = client.get(
        f"/incidents/{inc_id}",
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert detail.status_code == 200
    data = detail.json()
    assert data["status"] == "awaiting_approval"
    assert len(data["agent_steps"]) >= 4

    # Edit without reason_tag fails validation
    bad_dec = client.post(
        f"/incidents/{inc_id}/decision",
        json={"decision": "edited", "edited_steps": ["Step 1"]},
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert bad_dec.status_code == 422

    # Edit with reason_tag resolves incident and creates candidate KB doc
    ok_dec = client.post(
        f"/incidents/{inc_id}/decision",
        json={
            "decision": "edited",
            "edited_steps": ["Check SM37 log", "Check ST22", "Restart job"],
            "reason_tag": "missing_step",
            "comment": "Always check ST22 first",
        },
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert ok_dec.status_code == 200
    assert ok_dec.json()["incident_status"] == "resolved"

    candidate = (
        db_session.query(KBDoc)
        .filter(KBDoc.source_incident_id == inc_id, KBDoc.status == "candidate")
        .one()
    )

    admin_tok = _login(client, "admin@loopguard.local", "admin-pass")
    prom = client.post(
        f"/kb/{candidate.id}/promote",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert prom.status_code == 200
    assert prom.json()["status"] == "active"

    # Metrics and Config Audit (Phase 10)
    metrics = client.get("/metrics/summary", headers={"Authorization": f"Bearer {reviewer_tok}"})
    assert metrics.status_code == 200
    assert metrics.json()["dataset_label"] == "synthetic dataset"

    audit_resp = client.post(
        "/config-audit",
        json={
            "name": "OB52 Baseline Check",
            "baseline": {"require_dual_control": True, "sap_all": False},
            "snapshot": {"require_dual_control": False, "sap_all": True},
        },
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert audit_resp.status_code == 201
    assert len(audit_resp.json()["findings"]) == 2

    erp_state = client.get("/erp/state", headers={"Authorization": f"Bearer {reviewer_tok}"})
    assert erp_state.status_code == 200
    erp_data = erp_state.json()
    assert len(erp_data["objects"]) >= 1
    assert len(erp_data["executions"]) >= 1

    detail_after = client.get(
        f"/incidents/{inc_id}",
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert detail_after.status_code == 200
    assert len(detail_after.json()["executions"]) >= 1

    int_status = client.get(
        "/integrations/status",
        headers={"Authorization": f"Bearer {reviewer_tok}"},
    )
    assert int_status.status_code == 200
    assert int_status.json()["llm"]["provider"] == "gemini"
    assert int_status.json()["github_itsm"]["configured"] is False


def test_production_guard_rejects_default_secrets_and_checks_defaults() -> None:
    dev_cfg = Settings(_env_file=None)
    assert dev_cfg.auto_threshold == 0.80
    assert dev_cfg.min_sim == 0.55

    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None, APP_ENV="production")

    prod_cfg = Settings(
        _env_file=None,
        APP_ENV="production",
        JWT_SECRET="prod-jwt-secret-with-plenty-of-entropy-1234",
        WEBHOOK_SECRET="prod-webhook-secret-999",
        APPROVAL_TOKEN_SECRET="prod-approval-secret-999",
        SEED_ADMIN_PASSWORD="StrongProdAdminPassword!123",
        SEED_REVIEWER_PASSWORD="StrongProdReviewerPassword!123",
    )
    assert prod_cfg.app_env == "production"
