from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time


class ApprovalError(ValueError):
    pass


def _sign(secret: bytes, payload: bytes) -> str:
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def issue_approval(
    secret: str,
    *,
    incident_id: str,
    action_id: str,
    approver: str,
    ttl_seconds: int = 900,
    now: float | None = None,
) -> str:
    """Create an HMAC-signed approval bound to one incident, action and approver."""
    if not secret or len(secret) < 16:
        raise ApprovalError("Approval secret must be at least 16 characters")
    if not approver.strip():
        raise ApprovalError("Approver is required")
    if ttl_seconds < 1:
        raise ApprovalError("ttl_seconds must be positive")
    issued = time.time() if now is None else now
    body = json.dumps(
        {
            "incident": incident_id,
            "action": action_id,
            "approver": approver,
            "expires": int(issued + ttl_seconds),
        },
        sort_keys=True,
    ).encode()
    return base64.urlsafe_b64encode(body).decode() + "." + _sign(secret.encode(), body)


def verify_approval(
    secret: str,
    token: str | None,
    *,
    incident_id: str,
    action_id: str,
    allowed_approvers: frozenset[str] | None = None,
    now: float | None = None,
) -> str | None:
    """Return the approver name when the token is authentic, fresh and matches; else None."""
    if not secret or not token or "." not in token:
        return None
    encoded, _, signature = token.partition(".")
    try:
        body = base64.urlsafe_b64decode(encoded.encode())
        claims = json.loads(body)
    except (ValueError, json.JSONDecodeError):
        return None
    if not hmac.compare_digest(_sign(secret.encode(), body), signature):
        return None
    if not isinstance(claims, dict):
        return None
    current = time.time() if now is None else now
    expires = claims.get("expires")
    if type(expires) is not int or expires < current:
        return None
    if claims.get("incident") != incident_id or claims.get("action") != action_id:
        return None
    approver = claims.get("approver")
    if not isinstance(approver, str) or not approver:
        return None
    if allowed_approvers is not None and approver not in allowed_approvers:
        return None
    return approver
