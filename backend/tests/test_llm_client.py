"""Unit tests for LLMClient (cache, retry, budget, validation) and PII masking."""

from __future__ import annotations

import json

import pytest
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.orchestrator import process_incident
from app.config import Settings
from app.db.models import AgentStep, Incident
from app.llm.client import LLMBudgetExceededError, LLMClient, LLMOutputValidationError
from app.llm.pii import mask_pii
from app.llm.providers import ProviderResponse, TransientLLMError
from app.llm.schemas import TriageResult


class SequenceFakeProvider:
    """Fake LLM provider returning scripted responses or raising scripted errors."""

    def __init__(self, responses: list[ProviderResponse | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[str] = []

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        model: str,
        timeout_s: float,
    ) -> ProviderResponse:
        self.calls.append(user_prompt)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_pii_masks_email_phone_and_long_digits() -> None:
    raw = (
        "Contact jane.doe@example.com or +1-555-234-5678 regarding account 987654321012 "
        "and SSN 123-45-6789 for IDoc 000000491827."
    )
    res = mask_pii(raw)
    assert res.ok is True
    assert "jane.doe@example.com" not in res.masked_text
    assert "555-234-5678" not in res.masked_text
    assert "987654321012" not in res.masked_text
    assert "123-45-6789" not in res.masked_text
    assert "000000491827" in res.masked_text


def test_llm_client_success_and_cache_hit(db_session: Session, test_settings: Settings) -> None:
    valid_json = json.dumps(
        {
            "module": "BASIS",
            "priority": "P2",
            "error_code": None,
            "system": "ERP-PROD",
            "summary": "Nightly stock job cancelled in SM37",
            "missing_info": [],
            "contains_sensitive_action": False,
        }
    )
    fake = SequenceFakeProvider(
        [ProviderResponse(raw_text=valid_json, model="fake-1", tokens_in=50, tokens_out=20)]
    )
    client = LLMClient(settings=test_settings, provider=fake)

    out1, meta1 = client.generate_structured(
        db=db_session,
        step_name="triage",
        prompt_version="triage_v1",
        system_prompt="sys",
        user_prompt="user prompt 1",
        schema=TriageResult,
    )
    assert out1.module == "BASIS"
    assert meta1["cached"] is False
    assert len(fake.calls) == 1

    # Second identical call hits cache without calling provider
    out2, meta2 = client.generate_structured(
        db=db_session,
        step_name="triage",
        prompt_version="triage_v1",
        system_prompt="sys",
        user_prompt="user prompt 1",
        schema=TriageResult,
    )
    assert out2.module == "BASIS"
    assert meta2["cached"] is True
    assert len(fake.calls) == 1


def test_llm_client_retries_invalid_json_then_raises_and_escalates(
    db_session: Session,
    test_settings: Settings,
) -> None:
    fake = SequenceFakeProvider(
        [
            ProviderResponse(raw_text="{bad json", model="fake-1", tokens_in=10, tokens_out=5),
            ProviderResponse(
                raw_text='{"module":"NOPE"}',
                model="fake-1",
                tokens_in=10,
                tokens_out=5,
            ),
        ]
    )
    client = LLMClient(settings=test_settings, provider=fake)

    inc = Incident(
        source="test",
        raw_text="Contact bob@corp.com job failed",
        masked_text="Contact [EMAIL_REDACTED] job failed",
        status="new",
    )
    db_session.add(inc)
    db_session.flush()

    prop = process_incident(db_session, inc.id, llm_client=client, settings=test_settings)
    assert len(fake.calls) == 2
    assert "bob@corp.com" not in fake.calls[0]
    assert "[EMAIL_REDACTED]" in fake.calls[0]
    assert inc.status == "escalated"
    assert prop.route == "escalate"


def test_llm_client_transient_retry_and_budget_exceeded(
    db_session: Session,
    test_settings: Settings,
) -> None:
    valid_json = json.dumps(
        {
            "module": "FI",
            "priority": "P2",
            "error_code": "F5201",
            "system": "ERP",
            "summary": "Posting period closed",
            "missing_info": [],
            "contains_sensitive_action": True,
        }
    )
    cfg = test_settings.model_copy(update={"llm_daily_budget": 1, "llm_max_retries": 3})
    fake = SequenceFakeProvider(
        [
            TransientLLMError("HTTP 429 rate limited"),
            ProviderResponse(raw_text=valid_json, model="fake-1", tokens_in=30, tokens_out=15),
            ProviderResponse(raw_text=valid_json, model="fake-1", tokens_in=30, tokens_out=15),
        ]
    )
    client = LLMClient(settings=cfg, provider=fake)

    out, _ = client.generate_structured(
        db=db_session,
        step_name="triage",
        prompt_version="triage_v1",
        system_prompt="sys",
        user_prompt="ticket A",
        schema=TriageResult,
    )
    assert out.module == "FI"
    assert len(fake.calls) == 2  # 1st failed 429, 2nd succeeded

    # Budget=1 is now exhausted for a distinct prompt
    with pytest.raises(LLMBudgetExceededError):
        client.generate_structured(
            db=db_session,
            step_name="triage",
            prompt_version="triage_v1",
            system_prompt="sys",
            user_prompt="ticket B",
            schema=TriageResult,
        )


def test_hallucinated_citation_retries_once_then_escalates(
    db_session: Session,
    test_settings: Settings,
) -> None:
    triage_ok = json.dumps(
        {
            "module": "BASIS",
            "priority": "P2",
            "error_code": None,
            "system": "ERP",
            "summary": "SM37 cancelled",
            "missing_info": [],
            "contains_sensitive_action": False,
        }
    )
    hallucinated_prop = json.dumps(
        {
            "action_type": "send_instructions",
            "steps": ["Step 1"],
            "user_message": "Msg",
            "cited_doc_ids": [999999],
            "rationale": "Invented citation",
            "self_confidence": 0.99,
        }
    )
    fake = SequenceFakeProvider(
        [
            ProviderResponse(raw_text=triage_ok, model="fake", tokens_in=10, tokens_out=10),
            ProviderResponse(raw_text=hallucinated_prop, model="fake", tokens_in=10, tokens_out=10),
            ProviderResponse(raw_text=hallucinated_prop, model="fake", tokens_in=10, tokens_out=10),
        ]
    )
    client = LLMClient(settings=test_settings, provider=fake)
    inc = Incident(source="test", raw_text="SM37 job cancelled", masked_text="SM37 job cancelled")
    db_session.add(inc)
    db_session.flush()

    prop = process_incident(db_session, inc.id, llm_client=client, settings=test_settings)
    assert prop.route == "escalate"
    assert inc.status == "escalated"
    steps = db_session.query(AgentStep).filter(AgentStep.incident_id == inc.id).all()
    assert any(s.step_name == "propose" and s.error for s in steps)


def test_llm_client_validation_error_direct(
    db_session: Session,
    test_settings: Settings,
) -> None:
    fake = SequenceFakeProvider(
        [
            ProviderResponse(raw_text="not-json", model="fake", tokens_in=1, tokens_out=1),
            ProviderResponse(raw_text="still-not-json", model="fake", tokens_in=1, tokens_out=1),
        ]
    )
    client = LLMClient(settings=test_settings, provider=fake)
    with pytest.raises(LLMOutputValidationError):
        client.generate_structured(
            db=db_session,
            step_name="triage",
            prompt_version="triage_v1",
            system_prompt="sys",
            user_prompt="hello",
            schema=TriageResult,
        )
