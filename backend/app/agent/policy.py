"""Deterministic policy engine and composite confidence calculation."""

from __future__ import annotations

from typing import Protocol

from app.llm.schemas import ProposalOutput, TriageResult

RISK: dict[str, str] = {
    "send_instructions": "low",
    "request_more_info": "low",
    "restart_background_job": "medium",
    "reprocess_idoc": "medium",
    "grant_authorization": "high",
    "change_posting_period": "high",
    "config_change": "high",
    "escalate_l2": "n/a",
}


class PolicyConfig(Protocol):
    """Minimal configuration interface required by decide_route."""

    min_sim: float
    auto_threshold: float


def compute_agreement(top_docs: list[dict[str, object]]) -> float:
    """Compute agreement across top-3 retrieved docs (same module or action_type)."""
    if not top_docs:
        return 0.0
    top3 = top_docs[:3]
    lead_action = top3[0].get("action_type")
    lead_module = top3[0].get("module")
    matches = 0
    for doc in top3:
        if lead_action and doc.get("action_type") == lead_action:
            matches += 1
        elif lead_module and doc.get("module") == lead_module:
            matches += 0.5
    return round(min(1.0, matches / len(top3)), 4)


def compute_composite_confidence(
    *,
    top1_similarity: float,
    agreement: float,
    self_confidence: float,
) -> float:
    """Weighted confidence score per SPEC section 6.5."""
    score = 0.5 * top1_similarity + 0.3 * agreement + 0.2 * self_confidence
    return round(max(0.0, min(1.0, score)), 4)


def decide_route(
    proposal: ProposalOutput,
    triage: TriageResult,
    top_sim: float,
    composite: float,
    cfg: PolicyConfig,
    pii_ok: bool = True,
) -> tuple[str, str]:
    """Deterministic routing decision. Returns (route, reason)."""
    risk = RISK[proposal.action_type]
    if proposal.action_type in ("escalate_l2", "config_change"):
        return "escalate", "needs L2: high-risk or uncovered"
    if not pii_ok:
        return "approval", "needs approval: PII masking check failed"
    if risk != "low":
        return "approval", f"needs approval: {risk} risk action"
    if triage.contains_sensitive_action:
        return "approval", "needs approval: sensitive topic"
    if top_sim < cfg.min_sim:
        return "approval", "needs approval: weak evidence"
    if composite < cfg.auto_threshold:
        return "approval", "needs approval: low confidence"
    return "auto", "low risk, strong evidence, high confidence"
