"""Read-only tools exposed to the agent pipeline (strictly capped per incident)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agent.retrieve import hybrid_search
from app.connectors.mock_erp import MockErpConnector
from app.llm.embeddings import EmbeddingProvider


class ToolBudgetExceededError(Exception):
    """Raised when per-incident tool call or time budget is exceeded."""


@dataclass
class ToolContext:
    """Tracks tool call budget (max calls and max seconds) for a single incident."""

    db: Session
    max_calls: int = 4
    max_seconds: float = 30.0
    embedder: EmbeddingProvider | None = None
    calls_used: int = 0
    started_at: float = field(default_factory=time.monotonic)
    trace: list[dict[str, Any]] = field(default_factory=list)

    def _consume(self, tool_name: str, args: dict[str, Any]) -> None:
        elapsed = time.monotonic() - self.started_at
        if self.calls_used >= self.max_calls:
            raise ToolBudgetExceededError(f"Tool call cap ({self.max_calls}) exceeded")
        if elapsed > self.max_seconds:
            raise ToolBudgetExceededError(f"Tool time cap ({self.max_seconds}s) exceeded")
        self.calls_used += 1
        self.trace.append({"tool": tool_name, "args": args})

    def search_kb(self, query: str, module: str | None = None) -> list[dict[str, Any]]:
        """Read-only hybrid search over active runbooks."""
        self._consume("search_kb", {"query": query[:120], "module": module})
        docs = hybrid_search(
            self.db,
            query,
            module=module,
            doc_type="runbook",
            top_k=3,
            embedder=self.embedder,
        )
        return [
            {
                "id": d.id,
                "doc_code": d.doc_code,
                "title": d.title,
                "module": d.module,
                "risk": d.risk,
                "action_type": d.action_type,
                "snippet": d.snippet,
                "similarity": d.similarity,
                "rrf_score": d.rrf_score,
            }
            for d in docs
        ]

    def get_similar_incidents(self, text_query: str) -> list[dict[str, Any]]:
        """Read-only search over past resolved incidents in KB."""
        self._consume("get_similar_incidents", {"query": text_query[:120]})
        docs = hybrid_search(
            self.db,
            text_query,
            doc_type="resolved_incident",
            top_k=3,
            embedder=self.embedder,
        )
        return [
            {
                "id": d.id,
                "title": d.title,
                "module": d.module,
                "snippet": d.snippet,
                "similarity": d.similarity,
            }
            for d in docs
        ]

    def get_user_access(self, user_id: str) -> dict[str, Any]:
        """Read-only mock lookup of user roles."""
        self._consume("get_user_access", {"user_id": user_id})
        connector = MockErpConnector(self.db)
        return connector.read("get_user_access", {"user_id": user_id})

    def get_job_status(self, job_name: str) -> dict[str, Any]:
        """Read-only mock lookup of background job status."""
        self._consume("get_job_status", {"job_name": job_name})
        connector = MockErpConnector(self.db)
        return connector.read("get_job_status", {"job_name": job_name})

    def get_idoc_status(self, idoc_no: str) -> dict[str, Any]:
        """Read-only mock lookup of IDoc status."""
        self._consume("get_idoc_status", {"idoc_no": idoc_no})
        connector = MockErpConnector(self.db)
        return connector.read("get_idoc_status", {"idoc_no": idoc_no})
