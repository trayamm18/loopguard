"""Pydantic schemas for structured LLM outputs."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class TriageResult(BaseModel):
    """Structured triage classification extracted from a masked ticket."""

    module: Literal["FI", "MM", "SD", "BASIS", "SECURITY", "OTHER"]
    priority: Literal["P1", "P2", "P3", "P4"]
    error_code: Optional[str] = None
    system: Optional[str] = None
    summary: str = Field(..., min_length=1, max_length=200)
    missing_info: list[str] = Field(default_factory=list)
    contains_sensitive_action: bool = False

    @field_validator("summary", mode="before")
    @classmethod
    def _truncate_summary(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("summary must not be empty")
        return text[:200]


ActionType = Literal[
    "send_instructions",
    "request_more_info",
    "restart_background_job",
    "reprocess_idoc",
    "grant_authorization",
    "change_posting_period",
    "config_change",
    "escalate_l2",
]


class ProposalOutput(BaseModel):
    """Structured resolution proposal generated from retrieved KB evidence."""

    action_type: ActionType
    steps: list[str] = Field(default_factory=list)
    user_message: str = Field(..., min_length=1)
    cited_doc_ids: list[int] = Field(default_factory=list)
    rationale: str = Field(..., min_length=1)
    self_confidence: float = Field(..., ge=0.0, le=1.0)
