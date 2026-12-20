"""Audit recording service.

``record_audit_event`` only *adds* the row to the caller's session; it never
commits. Callers record the event before their own ``db.commit()`` so the
action and its audit row succeed or fail together in one transaction.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditAction, AuditEntityType, AuditLog

SYSTEM_ACTOR_ROLE = "SYSTEM"

# Keys that must never appear in audit details (checked case-insensitively as substrings).
_FORBIDDEN_DETAIL_KEY_PARTS = ("password", "hash", "token", "secret", "csrf", "cookie")


def _assert_safe_details(details: dict[str, Any]) -> None:
    for key, value in details.items():
        lowered = key.lower()
        if any(part in lowered for part in _FORBIDDEN_DETAIL_KEY_PARTS):
            raise ValueError(f"Audit details must not contain sensitive key '{key}'.")
        if isinstance(value, dict):
            _assert_safe_details(value)


def record_audit_event(
    db: Session,
    *,
    action: AuditAction,
    entity_type: AuditEntityType,
    entity_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    actor_role: str,
    subject_user_id: uuid.UUID | None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Add an append-only audit row to the current transaction (no commit)."""
    safe_details = dict(details or {})
    _assert_safe_details(safe_details)
    entry = AuditLog(
        action=action.value,
        entity_type=entity_type.value,
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        subject_user_id=subject_user_id,
        details=safe_details,
    )
    db.add(entry)
    return entry
