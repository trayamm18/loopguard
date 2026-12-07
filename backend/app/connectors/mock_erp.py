"""SAP-style Sandbox ERP connector backed by in-DB stateful ERP ledger and idempotency log."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.connectors import Action, ExecResult
from app.db.models import AuditLog, ConnectorExecution, MockErpObject


class MockErpConnector:
    """In-DB stateful sandbox ERP connector with strict idempotency and audit logging."""

    name = "sandbox_erp"

    def __init__(self, db: Session) -> None:
        self._db = db

    def _get_or_init_object(
        self,
        object_type: str,
        object_key: str,
        default_state: dict[str, Any],
    ) -> MockErpObject:
        obj = (
            self._db.query(MockErpObject)
            .filter(
                MockErpObject.object_type == object_type,
                MockErpObject.object_key == object_key,
            )
            .one_or_none()
        )
        if obj is None:
            obj = MockErpObject(
                object_type=object_type,
                object_key=object_key,
                state=default_state,
            )
            self._db.add(obj)
            self._db.flush()
        return obj

    def _audit(self, event: str, entity_id: str, details: dict[str, Any]) -> None:
        self._db.add(
            AuditLog(
                actor="connector:sandbox_erp",
                event=event,
                entity="connector_execution",
                entity_id=entity_id,
                details=details,
            )
        )
        self._db.flush()

    def read(self, op: str, params: dict[str, Any]) -> dict[str, Any]:
        """Read sandbox ERP object state (read-only)."""
        if op == "get_user_access":
            user_id = str(params.get("user_id", "unknown"))
            obj = self._get_or_init_object(
                "user_access",
                user_id,
                {"user_id": user_id, "roles": ["Z_ERP_BASE_DISPLAY"], "locked": False},
            )
            result = dict(obj.state)
        elif op == "get_job_status":
            job_name = str(params.get("job_name", "UNKNOWN_JOB"))
            obj = self._get_or_init_object(
                "job",
                job_name,
                {"job_name": job_name, "status": "Cancelled", "last_reason": "Lock timeout"},
            )
            result = dict(obj.state)
        elif op == "get_idoc_status":
            idoc_no = str(params.get("idoc_no", "000000000000"))
            obj = self._get_or_init_object(
                "idoc",
                idoc_no,
                {"idoc_no": idoc_no, "status": "51", "message": "Object locked by user"},
            )
            result = dict(obj.state)
        else:
            result = {"error": f"Unsupported read op: {op}"}

        self._audit("connector_read", op, {"op": op, "params": params})
        return result

    def execute(self, action: Action, idempotency_key: str) -> ExecResult:
        """Execute an approved action at most once per idempotency_key."""
        existing = (
            self._db.query(ConnectorExecution)
            .filter(ConnectorExecution.idempotency_key == idempotency_key)
            .one_or_none()
        )
        if existing is not None:
            self._audit(
                "connector_execute_duplicate",
                idempotency_key,
                {
                    "action_type": action.action_type,
                    "incident_id": action.incident_id,
                    "proposal_id": action.proposal_id,
                },
            )
            return ExecResult(
                ok=existing.status == "succeeded",
                connector=existing.connector_name,
                action_type=existing.action_type,
                idempotency_key=idempotency_key,
                duplicate=True,
                message=str(existing.result.get("message", "Idempotent replay")),
                details=dict(existing.result),
            )

        details: dict[str, Any] = {"incident_id": action.incident_id}
        if action.action_type == "restart_background_job":
            job_key = str(action.params.get("job_name") or f"JOB-INC-{action.incident_id}")
            obj = self._get_or_init_object(
                "job",
                job_key,
                {"job_name": job_key, "status": "Cancelled"},
            )
            restarts = int(obj.state.get("restart_count", 0)) + 1
            obj.state = {
                **obj.state,
                "status": "Finished",
                "restart_count": restarts,
            }
            message = f"Sandbox ERP job {job_key} restarted and completed (run #{restarts})."
            details.update(obj.state)
        elif action.action_type == "reprocess_idoc":
            idoc_key = str(action.params.get("idoc_no") or f"IDOC-{action.incident_id:06d}")
            obj = self._get_or_init_object("idoc", idoc_key, {"idoc_no": idoc_key, "status": "51"})
            count = int(obj.state.get("reprocess_count", 0)) + 1
            obj.state = {**obj.state, "status": "53", "reprocess_count": count}
            message = f"Sandbox ERP IDoc {idoc_key} reprocessed to status 53."
            details.update(obj.state)
        elif action.action_type == "grant_authorization":
            user_key = str(action.params.get("user_id") or f"user_{action.incident_id}")
            role = str(action.params.get("role") or "Z_APPROVED_ROLE")
            obj = self._get_or_init_object(
                "user_access",
                user_key,
                {"user_id": user_key, "roles": ["Z_ERP_BASE_DISPLAY"]},
            )
            roles = list(obj.state.get("roles", []))
            if role not in roles:
                roles.append(role)
            obj.state = {**obj.state, "roles": roles}
            message = f"Sandbox ERP role {role} granted to {user_key}."
            details.update(obj.state)
        elif action.action_type == "change_posting_period":
            period_key = str(action.params.get("company_code") or "1000")
            obj = self._get_or_init_object(
                "posting_period",
                period_key,
                {"company_code": period_key, "open_period": "2026-12"},
            )
            updates = int(obj.state.get("update_count", 0)) + 1
            obj.state = {**obj.state, "status": "temporarily_open", "update_count": updates}
            message = f"Sandbox ERP posting period opened for company code {period_key}."
            details.update(obj.state)
        else:
            message = f"Recorded communication action '{action.action_type}'."

        details["message"] = message
        self._db.add(
            ConnectorExecution(
                idempotency_key=idempotency_key,
                connector_name=self.name,
                action_type=action.action_type,
                status="succeeded",
                result=details,
            )
        )
        self._audit(
            "connector_execute",
            idempotency_key,
            {
                "connector": self.name,
                "action_type": action.action_type,
                "incident_id": action.incident_id,
                "proposal_id": action.proposal_id,
                "message": message,
            },
        )
        return ExecResult(
            ok=True,
            connector=self.name,
            action_type=action.action_type,
            idempotency_key=idempotency_key,
            duplicate=False,
            message=message,
            details=details,
        )
