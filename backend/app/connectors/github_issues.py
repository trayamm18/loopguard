"""GitHub Issues connector acting as a live ITSM integration for L2 escalations."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.connectors import Action, ExecResult
from app.db.models import AuditLog, ConnectorExecution


class GithubIssuesConnector:
    """Creates real GitHub issues for L2 escalations when GITHUB_TOKEN + GITHUB_REPO are set."""

    name = "github_issues"

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self._db = db
        self._settings = settings or get_settings()

    def read(self, op: str, params: dict[str, Any]) -> dict[str, Any]:
        return {
            "op": op,
            "configured": bool(self._settings.github_token and self._settings.github_repo),
            "repo": self._settings.github_repo or None,
            "params": params,
        }

    def execute(self, action: Action, idempotency_key: str) -> ExecResult:
        existing = (
            self._db.query(ConnectorExecution)
            .filter(ConnectorExecution.idempotency_key == idempotency_key)
            .one_or_none()
        )
        if existing is not None:
            return ExecResult(
                ok=existing.status == "succeeded",
                connector=existing.connector_name,
                action_type=existing.action_type,
                idempotency_key=idempotency_key,
                duplicate=True,
                message=str(existing.result.get("message", "Idempotent ITSM replay")),
                details=dict(existing.result),
            )

        title = f"[LoopGuard L2] Incident #{action.incident_id}: {action.action_type}"
        body = (
            f"Automated L2 escalation context pack for Incident #{action.incident_id}.\n\n"
            f"- **Summary:** {action.params.get('summary', 'N/A')}\n"
            f"- **Route Reason:** {action.params.get('route_reason', 'N/A')}\n"
        )

        if not (self._settings.github_token and self._settings.github_repo):
            details: dict[str, Any] = {
                "mode": "not_configured",
                "title": title,
                "message": (
                    "GitHub Issues ITSM not configured (set GITHUB_TOKEN and GITHUB_REPO in .env)."
                ),
            }
            self._db.add(
                AuditLog(
                    actor="connector:github_issues",
                    event="itsm_escalation_unconfigured",
                    entity="incident",
                    entity_id=str(action.incident_id),
                    details=details,
                )
            )
            self._db.flush()
            return ExecResult(
                ok=False,
                connector=self.name,
                action_type=action.action_type,
                idempotency_key=idempotency_key,
                duplicate=False,
                message=str(details["message"]),
                details=details,
            )

        url = f"https://api.github.com/repos/{self._settings.github_repo}/issues"
        headers = {
            "Authorization": f"Bearer {self._settings.github_token}",
            "Accept": "application/vnd.github+json",
        }
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    url,
                    headers=headers,
                    json={"title": title, "body": body, "labels": ["loopguard-l2"]},
                )
                resp.raise_for_status()
                issue_data = resp.json()
            details = {
                "mode": "github_api",
                "issue_number": issue_data.get("number"),
                "issue_url": issue_data.get("html_url"),
                "message": f"Created GitHub issue #{issue_data.get('number')}",
            }
            status_val = "succeeded"
            ok = True
        except Exception as exc:
            details = {
                "mode": "github_api_error",
                "error": str(exc),
                "message": f"GitHub API request failed: {exc}",
            }
            status_val = "failed"
            ok = False

        self._db.add(
            ConnectorExecution(
                idempotency_key=idempotency_key,
                connector_name=self.name,
                action_type=action.action_type,
                status=status_val,
                result=details,
            )
        )
        self._db.add(
            AuditLog(
                actor="connector:github_issues",
                event="itsm_escalation",
                entity="incident",
                entity_id=str(action.incident_id),
                details=details,
            )
        )
        self._db.flush()
        return ExecResult(
            ok=ok,
            connector=self.name,
            action_type=action.action_type,
            idempotency_key=idempotency_key,
            duplicate=False,
            message=str(details["message"]),
            details=details,
        )
