"""Unit tests covering every branch of the deterministic policy engine."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.agent.policy import RISK, compute_composite_confidence, decide_route
from app.llm.schemas import ProposalOutput, TriageResult


@dataclass
class DummyPolicyCfg:
    min_sim: float = 0.55
    auto_threshold: float = 0.80


def _triage(*, sensitive: bool = False) -> TriageResult:
    return TriageResult(
        module="FI",
        priority="P3",
        error_code=None,
        system="ERP",
        summary="Test summary",
        missing_info=[],
        contains_sensitive_action=sensitive,
    )


def _proposal(action_type: str, self_conf: float = 0.9) -> ProposalOutput:
    return ProposalOutput(
        action_type=action_type,  # type: ignore[arg-type]
        steps=["Step 1"],
        user_message="User reply",
        cited_doc_ids=[],
        rationale="Rationale",
        self_confidence=self_conf,
    )


@pytest.mark.parametrize("action_type", ["escalate_l2", "config_change"])
def test_escalate_actions_always_escalate(action_type: str) -> None:
    route, reason = decide_route(
        _proposal(action_type, 1.0),
        _triage(sensitive=False),
        top_sim=0.99,
        composite=0.99,
        cfg=DummyPolicyCfg(),
    )
    assert route == "escalate"
    assert "L2" in reason


@pytest.mark.parametrize(
    "action_type",
    ["restart_background_job", "reprocess_idoc", "grant_authorization", "change_posting_period"],
)
def test_medium_and_high_risk_actions_never_auto(action_type: str) -> None:
    assert RISK[action_type] in ("medium", "high")
    route, reason = decide_route(
        _proposal(action_type, 1.0),
        _triage(sensitive=False),
        top_sim=0.99,
        composite=0.99,
        cfg=DummyPolicyCfg(),
    )
    assert route == "approval"
    assert RISK[action_type] in reason


def test_low_risk_branches() -> None:
    cfg = DummyPolicyCfg()
    prop = _proposal("send_instructions")

    # Sensitive flag blocks auto
    r1, reason1 = decide_route(prop, _triage(sensitive=True), 0.9, 0.9, cfg)
    assert r1 == "approval" and "sensitive" in reason1

    # PII masking failure blocks auto
    r2, reason2 = decide_route(prop, _triage(sensitive=False), 0.9, 0.9, cfg, pii_ok=False)
    assert r2 == "approval" and "PII" in reason2

    # Weak similarity blocks auto
    r3, reason3 = decide_route(prop, _triage(sensitive=False), 0.40, 0.9, cfg)
    assert r3 == "approval" and "weak evidence" in reason3

    # Low composite confidence blocks auto
    r4, reason4 = decide_route(prop, _triage(sensitive=False), 0.70, 0.75, cfg)
    assert r4 == "approval" and "low confidence" in reason4

    # All gates pass -> auto
    r5, reason5 = decide_route(prop, _triage(sensitive=False), 0.85, 0.85, cfg)
    assert r5 == "auto" and "low risk" in reason5


def test_composite_confidence_weighting() -> None:
    score = compute_composite_confidence(
        top1_similarity=0.80,
        agreement=1.0,
        self_confidence=0.50,
    )
    assert score == pytest.approx(0.80, abs=1e-4)
