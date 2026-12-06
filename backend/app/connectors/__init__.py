"""Connector protocol and shared action/result structures."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class Action:
    """Validated action dispatched to a downstream ERP or ITSM connector."""

    action_type: str
    incident_id: int
    proposal_id: int
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExecResult:
    """Structured result from a connector execution."""

    ok: bool
    connector: str
    action_type: str
    idempotency_key: str
    duplicate: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)


class Connector(Protocol):
    """Protocol for SAP-style ERP and ITSM connectors."""

    def read(self, op: str, params: dict[str, Any]) -> dict[str, Any]: ...

    def execute(self, action: Action, idempotency_key: str) -> ExecResult: ...
