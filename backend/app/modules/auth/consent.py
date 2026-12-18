from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.modules.auth.models import ConsentRecord


def grant_consent(
    db: Session,
    *,
    user_id: uuid.UUID,
    consent_type: str,
    policy_version: str,
    purpose: str,
    granted_at: datetime | None = None,
) -> ConsentRecord:
    """Create a new active ConsentRecord row, preserving prior consent history."""
    record = ConsentRecord(
        user_id=user_id,
        consent_type=consent_type,
        policy_version=policy_version,
        granted=True,
        purpose=purpose,
        granted_at=granted_at or datetime.now(timezone.utc),
        revoked_at=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def revoke_consent(
    db: Session,
    *,
    consent_record_id: uuid.UUID,
    revoked_at: datetime | None = None,
) -> ConsentRecord:
    """Revoke an existing active ConsentRecord by updating that record in place."""
    record = db.get(ConsentRecord, consent_record_id)
    if record is None:
        raise ValueError("Consent record not found.")
    if record.revoked_at is not None or not record.granted:
        raise ValueError("Consent record is already revoked or inactive.")

    record.granted = False
    record.revoked_at = revoked_at or datetime.now(timezone.utc)
    db.commit()
    db.refresh(record)
    return record
