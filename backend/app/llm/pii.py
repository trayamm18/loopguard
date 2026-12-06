"""PII masking before any LLM call."""

from __future__ import annotations

import re
from dataclasses import dataclass

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?!\w)"
)
CARD_DASHED_RE = re.compile(r"\b(?:\d{4}[-\s]){3}\d{4}\b")
# Mask long numeric identifiers (9+ digits) unless preceded by SAP doc prefixes like IDoc/PO/Order
SAP_DOC_PREFIX_RE = re.compile(r"(?i)\b(?:idoc|po|order|document|invoice|material)\s*#?\s*$")
LONG_DIGITS_RE = re.compile(r"\b\d{9,}\b")


@dataclass(frozen=True)
class PiiMaskResult:
    """Outcome of masking PII in ticket text."""

    masked_text: str
    ok: bool
    redactions: dict[str, int]


def mask_pii(text: str) -> PiiMaskResult:
    """Mask emails, phone numbers, SSNs, card numbers, and long digit sequences."""
    counts = {"email": 0, "ssn": 0, "phone": 0, "card": 0, "long_id": 0}
    try:
        masked = text

        def _sub_email(match: re.Match[str]) -> str:
            counts["email"] += 1
            return "[EMAIL_REDACTED]"

        def _sub_ssn(match: re.Match[str]) -> str:
            counts["ssn"] += 1
            return "[GOV_ID_REDACTED]"

        def _sub_card(match: re.Match[str]) -> str:
            counts["card"] += 1
            return "[CARD_REDACTED]"

        def _sub_phone(match: re.Match[str]) -> str:
            counts["phone"] += 1
            return "[PHONE_REDACTED]"

        def _sub_long_digits(match: re.Match[str]) -> str:
            start = match.start()
            prefix = masked[max(0, start - 20) : start]
            if SAP_DOC_PREFIX_RE.search(prefix):
                return match.group(0)
            counts["long_id"] += 1
            return "[ID_REDACTED]"

        masked = EMAIL_RE.sub(_sub_email, masked)
        masked = SSN_RE.sub(_sub_ssn, masked)
        masked = CARD_DASHED_RE.sub(_sub_card, masked)
        masked = PHONE_RE.sub(_sub_phone, masked)
        masked = LONG_DIGITS_RE.sub(_sub_long_digits, masked)

        # Verify no raw email survived masking
        residual_email = EMAIL_RE.search(masked) is not None
        return PiiMaskResult(masked_text=masked, ok=not residual_email, redactions=counts)
    except Exception:
        return PiiMaskResult(masked_text=text, ok=False, redactions=counts)
