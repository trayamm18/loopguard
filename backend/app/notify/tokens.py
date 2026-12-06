"""HMAC-signed, one-time, expiring approval tokens bound to proposal_id."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import ApprovalToken


class InvalidApprovalTokenError(Exception):
    """Raised when an approval token is invalid, expired, or already used."""


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _sign(payload_b64: str, secret: str) -> str:
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return _b64u_encode(sig)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_approval_token(
    db: Session,
    *,
    proposal_id: int,
    action_hint: str | None = None,
    settings: Settings | None = None,
) -> str:
    """Create a one-time HMAC-signed token bound to a proposal_id."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=cfg.approval_token_ttl_min)
    payload = {
        "pid": proposal_id,
        "act": action_hint,
        "nonce": secrets.token_urlsafe(12),
        "exp": int(expires_at.timestamp()),
    }
    payload_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig_b64 = _sign(payload_b64, cfg.approval_token_secret)
    token = f"{payload_b64}.{sig_b64}"

    db.add(
        ApprovalToken(
            token_hash=_token_hash(token),
            proposal_id=proposal_id,
            action_hint=action_hint,
            expires_at=expires_at,
        )
    )
    db.flush()
    return token


def consume_approval_token(
    db: Session,
    token: str,
    *,
    settings: Settings | None = None,
) -> ApprovalToken:
    """Verify HMAC signature, expiration, and one-time usage, then mark as used."""
    cfg = settings or get_settings()
    if "." not in token:
        raise InvalidApprovalTokenError("Malformed approval token")
    payload_b64, sig_b64 = token.split(".", 1)
    expected_sig = _sign(payload_b64, cfg.approval_token_secret)
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise InvalidApprovalTokenError("Invalid approval token signature")

    try:
        payload = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise InvalidApprovalTokenError("Invalid token payload") from exc

    now = datetime.now(timezone.utc)
    if int(payload.get("exp", 0)) < int(now.timestamp()):
        raise InvalidApprovalTokenError("Approval token expired")

    record = (
        db.query(ApprovalToken).filter(ApprovalToken.token_hash == _token_hash(token)).one_or_none()
    )
    if record is None:
        raise InvalidApprovalTokenError("Approval token not found")
    if record.proposal_id != int(payload.get("pid", -1)):
        raise InvalidApprovalTokenError("Proposal binding mismatch")
    if record.used_at is not None:
        raise InvalidApprovalTokenError("Approval token already used")

    exp_dt = record.expires_at
    if exp_dt.tzinfo is None:
        exp_dt = exp_dt.replace(tzinfo=timezone.utc)
    if exp_dt < now:
        raise InvalidApprovalTokenError("Approval token expired")

    record.used_at = now
    db.flush()
    return record
