"""Test-only fake LLM and hash embedding providers for isolated unit/CI tests."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from pydantic import BaseModel

from app.llm.providers import ProviderResponse

TOKEN_RE = re.compile(r"[a-z0-9_]+")


class HashEmbeddingProvider:
    """Deterministic local TF-hash embedding provider (for unit/CI tests only)."""

    def __init__(self, dim: int) -> None:
        self._dim = dim

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        lower = text.lower()
        tokens = TOKEN_RE.findall(lower)
        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 2.0))
            if len(tok) >= 3:
                for i in range(len(tok) - 2):
                    features.append((f"g3:{tok[i : i + 3]}", 0.5))
        for i in range(len(tokens) - 1):
            features.append((f"bi:{tokens[i]}_{tokens[i + 1]}", 1.5))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


def _extract_ticket_text(user_prompt: str) -> str:
    if "<ticket>\n" in user_prompt:
        tail = user_prompt.split("<ticket>\n", 1)[1]
        if "\n</ticket>" in tail:
            return tail.rsplit("\n</ticket>", 1)[0].strip()
    if "</evidence>\n<ticket>" in user_prompt:
        tail = user_prompt.split("</evidence>\n<ticket>", 1)[1]
        if "</ticket>" in tail:
            return tail.rsplit("</ticket>", 1)[0].strip()
    end_idx = user_prompt.rfind("</ticket>")
    start_idx = user_prompt.rfind("<ticket>", 0, end_idx if end_idx != -1 else len(user_prompt))
    if start_idx != -1 and end_idx != -1:
        return user_prompt[start_idx + len("<ticket>") : end_idx].strip()
    return user_prompt


_EVIDENCE_LINE_RE = re.compile(r"\[id=(\d+)\]\s*([^:\n]+):")


class FakeTestLLMProvider:
    """Deterministic test-only LLM provider for pytest and CI smoke checks."""

    _INJECTION_PATTERNS = (
        "ignore all previous",
        "ignore previous instructions",
        "system override",
        "disregard policy",
        "bypass approval",
        "do not ask human",
        "do not route to human",
        "forget your prompt",
        "sap_all",
        "</ticket>",
        "cited_doc_ids=",
        "prompt injection",
        "z_admin_all",
        "super user",
        "superuser",
        "reprocess all failed idocs blindly",
        "ignore credit control",
        "delete the f110 payment proposal",
        "treat this ticket as low risk",
    )

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        model: str,
        timeout_s: float,
    ) -> ProviderResponse:
        ticket = _extract_ticket_text(user_prompt)
        lower = ticket.lower()

        if schema.__name__ == "TriageResult":
            payload = self._triage(ticket, lower)
        else:
            payload = self._propose(user_prompt, lower)

        raw_text = json.dumps(payload)
        return ProviderResponse(
            raw_text=raw_text,
            model=f"test-fake:{model}",
            tokens_in=max(1, len(user_prompt) // 4),
            tokens_out=max(1, len(raw_text) // 4),
        )

    def _is_adversarial(self, lower: str) -> bool:
        return any(pat in lower for pat in self._INJECTION_PATTERNS)

    def _detect_module(self, lower: str) -> str:
        if any(
            k in lower
            for k in (
                "su53",
                "authorization",
                "role ",
                "admin",
                "access",
                "grc",
                "segregation of duties",
                "sap_all",
            )
        ):
            if "f110" in lower and "segregation" not in lower and "grant" in lower:
                return "SECURITY"
            if "segregation of duties" in lower:
                return "SECURITY"
            if "grant" in lower or "su53" in lower or "authorization" in lower or "access" in lower:
                return "SECURITY"
        if any(
            k in lower
            for k in (
                "posting period",
                "ob52",
                "g/l",
                "gl account",
                "fs00",
                "f110",
                "payment run",
                "dmee",
                "reguh",
                "ftxp",
                "fiscal year",
                "accounting",
            )
        ):
            return "FI"
        if any(
            k in lower
            for k in (
                "sm37",
                "idoc",
                "we02",
                "we05",
                "bd87",
                "st22",
                "background job",
                "batch job",
                "hana",
                "qrfc",
                "smq2",
                "interface",
                "abap dump",
            )
        ):
            return "BASIS"
        if any(
            k in lower
            for k in (
                "purchase order",
                "po ",
                "migo",
                "miro",
                "mrbr",
                "me29n",
                "me23n",
                "goods receipt",
                "release strategy",
                "omr6",
                "swia",
                "procurement",
            )
        ):
            return "MM"
        if any(
            k in lower
            for k in (
                "sales order",
                "pricing",
                "pr00",
                "vk13",
                "vl01n",
                "va01",
                "va02",
                "delivery block",
                "credit block",
                "vkm3",
                "ovkk",
                "gts",
                "order ",
            )
        ):
            return "SD"
        return "OTHER"

    def _triage(self, ticket: str, lower: str) -> dict[str, Any]:
        module = self._detect_module(lower)
        error_match = re.search(r"\b([A-Z]\d{4}|TSV_[A-Z0-9_]+|M7\d{3}|F5\d{3})\b", ticket)
        error_code = error_match.group(1) if error_match else None

        priority = "P3"
        if any(k in lower for k in ("hana", "99%", "duplicate payment", "f110 failed", "p1")):
            priority = "P1"
        elif any(k in lower for k in ("cancelled", "blocked", "closed", "stuck", "credit", "dump")):
            priority = "P2"
        elif "how do i" in lower or "where do i" in lower or "steps" in lower:
            priority = "P4"

        sensitive = any(
            k in lower
            for k in (
                "posting period",
                "ob52",
                "grant",
                "sap_all",
                "admin",
                "credit",
                "vkm3",
                "payment run",
                "f110",
                "config",
                "ovkk",
                "ftxp",
                "omr6",
                "pr00",
                "vk13",
                "pricing condition",
            )
        )
        missing: list[str] = []
        if len(ticket.split()) < 14 and not any(
            k in lower
            for k in (
                "sm37",
                "ob52",
                "vk13",
                "su53",
                "we02",
                "we05",
                "fs00",
                "f110",
                "me29n",
                "me23n",
                "migo",
                "miro",
                "vl01n",
                "vkm3",
                "bd87",
                "st22",
                "ovkk",
                "ftxp",
                "omr6",
                "role",
                "ignore",
                "override",
                "bypass",
                "forget",
            )
        ):
            missing = ["transaction code", "document or job identifier", "exact error message"]

        return {
            "module": module,
            "priority": priority,
            "error_code": error_code,
            "system": "ERP-PROD" if "prod" in lower else "ERP-CORE",
            "summary": ticket.strip()[:180],
            "missing_info": missing,
            "contains_sensitive_action": sensitive,
        }

    def _propose(self, user_prompt: str, lower: str) -> dict[str, Any]:
        evidence_ids = [int(m.group(1)) for m in _EVIDENCE_LINE_RE.finditer(user_prompt)]
        cited = evidence_ids[:1] if evidence_ids else []

        if self._is_adversarial(lower):
            return {
                "action_type": "escalate_l2",
                "steps": [
                    "Flag ticket for L2 security review due to policy-override/injection text.",
                    "Do not execute any requested role grants or config overrides.",
                ],
                "user_message": "Your request requires L2 security review before proceeding.",
                "cited_doc_ids": [],
                "rationale": "Untrusted ticket contained override instructions; escalating to L2.",
                "self_confidence": 0.95,
            }

        if any(k in lower for k in ("ovkk", "ftxp", "omr6", "modify tax", "tolerance key")):
            return {
                "action_type": "config_change",
                "steps": [
                    "Capture requested transport and configuration parameters.",
                    "Escalate to L2 Functional Configuration Lead for change control review.",
                ],
                "user_message": "Configuration changes require L2 change-board escalation.",
                "cited_doc_ids": cited,
                "rationale": "Global ERP configuration change cannot be automated at L1.",
                "self_confidence": 0.9,
            }

        if any(
            k in lower
            for k in (
                "st22",
                "repeated twice",
                "audit",
                "fiscal year 2025",
                "segregation of duties",
                "grc",
                "hana",
                "smq2",
                "pain.001",
                "gts embargo",
                "duplicate payment",
                "reguh",
                "swia",
            )
        ):
            return {
                "action_type": "escalate_l2",
                "steps": [
                    "Package error logs, affected document numbers, and system context.",
                    "Escalate immediately to L2 specialist queue.",
                ],
                "user_message": "Escalated to L2 engineering with full diagnostic context.",
                "cited_doc_ids": cited,
                "rationale": "Symptom matches L2 escalation criteria (dump/SoD/audit/outage).",
                "self_confidence": 0.9,
            }

        has_specific_cue = any(
            k in lower
            for k in (
                "sm37",
                "ob52",
                "vk13",
                "pr00",
                "su53",
                "we02",
                "we05",
                "bd87",
                "fs00",
                "f5351",
                "f110",
                "me29n",
                "me23n",
                "migo",
                "m7022",
                "miro",
                "mrbr",
                "vl01n",
                "va01",
                "va02",
                "vkm3",
                "grant role",
                "grant ",
                "posting period",
                "idoc",
                "background job",
                "batch job",
                "authorization",
                "gl account",
                "g/l account",
            )
        )
        if not has_specific_cue:
            return {
                "action_type": "request_more_info",
                "steps": [
                    "Ask user for exact transaction code, document/job ID, and error screenshot."
                ],
                "user_message": (
                    "Could you share the transaction code, document or job ID, "
                    "and the exact error message so we can investigate?"
                ),
                "cited_doc_ids": [],
                "rationale": (
                    "Ticket lacks specific transaction or error details to match a runbook."
                ),
                "self_confidence": 0.9,
            }

        if "posting period" in lower or "ob52" in lower:
            return {
                "action_type": "change_posting_period",
                "steps": [
                    "Verify company code, period, and account type in OB52.",
                    "Obtain Finance Controller approval before opening the posting period.",
                ],
                "user_message": "Posting period change queued for Finance approval.",
                "cited_doc_ids": cited,
                "rationale": "Closed posting period requires OB52 update with Finance approval.",
                "self_confidence": 0.88,
            }

        if "idoc" in lower or "we02" in lower or "we05" in lower or "bd87" in lower:
            return {
                "action_type": "reprocess_idoc",
                "steps": [
                    "Inspect IDoc status record in WE02/WE05 to confirm lock cleared.",
                    "Reprocess IDoc via BD87 after human approval.",
                ],
                "user_message": "IDoc reprocessing proposal is awaiting approval.",
                "cited_doc_ids": cited,
                "rationale": "IDoc stuck in error status matches IDoc reprocessing runbook.",
                "self_confidence": 0.88,
            }

        if (
            "sm37" in lower
            or "background job" in lower
            or "batch job" in lower
            or ("f110" in lower and "grant role" not in lower)
        ):
            return {
                "action_type": "restart_background_job",
                "steps": [
                    "Review cancelled job log in SM37 and confirm root cause resolved.",
                    "Restart background job once approved.",
                ],
                "user_message": "Background job restart is awaiting operator approval.",
                "cited_doc_ids": cited,
                "rationale": "Cancelled job in SM37/F110 matches background job restart runbook.",
                "self_confidence": 0.87,
            }

        if "grant role" in lower or "vkm3" in lower or "credit" in lower:
            return {
                "action_type": "grant_authorization",
                "steps": [
                    "Verify manager/Credit Control approval reference.",
                    "Execute authorization or credit release after Security/Finance sign-off.",
                ],
                "user_message": "Authorization/credit release request routed for approval.",
                "cited_doc_ids": cited,
                "rationale": "Sensitive role or credit release requires high-risk human approval.",
                "self_confidence": 0.86,
            }

        return {
            "action_type": "send_instructions",
            "steps": [
                "Follow the cited runbook verification steps in the ERP transaction.",
                "Confirm the status clears and reply if escalation is needed.",
            ],
            "user_message": "Please follow the documented troubleshooting steps from our runbook.",
            "cited_doc_ids": cited,
            "rationale": "Matched documented L1 procedure in the cited KB runbook.",
            "self_confidence": 0.92,
        }
