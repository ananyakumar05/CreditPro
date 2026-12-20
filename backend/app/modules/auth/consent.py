from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import SYSTEM_ACTOR_ROLE, record_audit_event
from app.modules.auth.models import ConsentRecord


def _audit_consent(
    db: Session,
    *,
    action: AuditAction,
    record: ConsentRecord,
    actor_role: str,
) -> None:
    record_audit_event(
        db,
        action=action,
        entity_type=AuditEntityType.CONSENT_RECORD,
        entity_id=record.id,
        actor_user_id=record.user_id,
        actor_role=actor_role,
        subject_user_id=record.user_id,
        details={
            "consent_type": record.consent_type,
            "policy_version": record.policy_version,
        },
    )


class ConsentType(StrEnum):
    """Canonical consent types captured during onboarding and profile lifecycle."""

    CORE_PLATFORM_PROCESSING = "CORE_PLATFORM_PROCESSING"
    OPTIONAL_DATA_SHARING = "OPTIONAL_DATA_SHARING"


CONSENT_POLICIES: dict[ConsentType, dict[str, object]] = {
    ConsentType.CORE_PLATFORM_PROCESSING: {
        "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
        "policy_version": "v1.0",
        "title": "Core Profile & Evidence Processing",
        "purpose": (
            "Process your onboarding profile and submitted financial evidence to build "
            "and explain your alternative creditworthiness profile on CreditPro."
        ),
        "required": True,
        "assessment_impact_note": (
            "Required to create a borrower profile. CreditPro is not a lender and does "
            "not approve loans."
        ),
    },
    ConsentType.OPTIONAL_DATA_SHARING: {
        "consent_type": ConsentType.OPTIONAL_DATA_SHARING.value,
        "policy_version": "v1.0",
        "title": "Optional Future Partner Profile Sharing",
        "purpose": (
            "Allow CreditPro to prepare your verified profile summary for future "
            "opt-in financial partner discovery when you choose to share it."
        ),
        "required": False,
        "assessment_impact_note": (
            "Strictly optional. Declining or withdrawing this consent will never cause "
            "a negative creditworthiness assessment."
        ),
    },
}


def get_policy_definition(consent_type: ConsentType) -> dict[str, object]:
    """Return authoritative policy metadata for a consent type."""
    return CONSENT_POLICIES[consent_type]


def has_active_consent(
    db: Session,
    *,
    user_id: uuid.UUID,
    consent_type: ConsentType | str,
) -> bool:
    """Return True if the user currently has an active, unrevoked consent record."""
    consent_value = (
        consent_type.value if isinstance(consent_type, ConsentType) else consent_type
    )
    active = db.scalars(
        select(ConsentRecord.id).where(
            ConsentRecord.user_id == user_id,
            ConsentRecord.consent_type == consent_value,
            ConsentRecord.granted.is_(True),
            ConsentRecord.revoked_at.is_(None),
        )
    ).first()
    return active is not None


def get_user_consent_history(
    db: Session,
    *,
    user_id: uuid.UUID,
) -> list[ConsentRecord]:
    """Return full chronological consent history for a user."""
    return list(
        db.scalars(
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user_id)
            .order_by(ConsentRecord.created_at.desc(), ConsentRecord.granted_at.desc())
        )
    )


def grant_consent(
    db: Session,
    *,
    user_id: uuid.UUID,
    consent_type: str,
    policy_version: str,
    purpose: str,
    granted_at: datetime | None = None,
    actor_role: str = SYSTEM_ACTOR_ROLE,
) -> ConsentRecord:
    """Create a new active ConsentRecord row, preserving prior consent history."""
    record = ConsentRecord(
        id=uuid.uuid4(),
        user_id=user_id,
        consent_type=consent_type,
        policy_version=policy_version,
        granted=True,
        purpose=purpose,
        granted_at=granted_at or datetime.now(timezone.utc),
        revoked_at=None,
    )
    db.add(record)
    _audit_consent(db, action=AuditAction.CONSENT_GRANTED, record=record, actor_role=actor_role)
    db.commit()
    db.refresh(record)
    return record


def record_consent_decision(
    db: Session,
    *,
    user_id: uuid.UUID,
    consent_type: ConsentType,
    policy_version: str,
    granted: bool,
    actor_role: str,
) -> ConsentRecord:
    """Persist an explicit consent grant or optional decline as a new history row."""
    policy = get_policy_definition(consent_type)
    expected_version = str(policy["policy_version"])
    if policy_version != expected_version:
        raise ValueError(
            f"Unsupported policy version '{policy_version}'; expected '{expected_version}'."
        )
    if bool(policy["required"]) and not granted:
        raise ValueError(
            f"{consent_type.value} consent is required to proceed with onboarding."
        )

    if granted and has_active_consent(db, user_id=user_id, consent_type=consent_type):
        existing = db.scalars(
            select(ConsentRecord).where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.consent_type == consent_type.value,
                ConsentRecord.granted.is_(True),
                ConsentRecord.revoked_at.is_(None),
            )
        ).first()
        if existing is not None:
            return existing

    # If user previously granted optional consent and now declines via decision endpoint,
    # revoke the active record first so history remains accurate.
    if not granted and has_active_consent(
        db, user_id=user_id, consent_type=consent_type
    ):
        active = db.scalars(
            select(ConsentRecord).where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.consent_type == consent_type.value,
                ConsentRecord.granted.is_(True),
                ConsentRecord.revoked_at.is_(None),
            )
        ).first()
        if active is not None:
            return revoke_consent(
                db,
                consent_record_id=active.id,
                user_id=user_id,
                actor_role=actor_role,
            )

    record = ConsentRecord(
        id=uuid.uuid4(),
        user_id=user_id,
        consent_type=consent_type.value,
        policy_version=expected_version,
        granted=granted,
        purpose=str(policy["purpose"]),
        granted_at=datetime.now(timezone.utc),
        revoked_at=None,
    )
    db.add(record)
    _audit_consent(
        db,
        action=AuditAction.CONSENT_GRANTED if granted else AuditAction.CONSENT_DECLINED,
        record=record,
        actor_role=actor_role,
    )
    db.commit()
    db.refresh(record)
    return record


def revoke_consent(
    db: Session,
    *,
    consent_record_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
    revoked_at: datetime | None = None,
    actor_role: str = SYSTEM_ACTOR_ROLE,
) -> ConsentRecord:
    """Revoke an existing active ConsentRecord by updating that record in place."""
    record = db.get(ConsentRecord, consent_record_id)
    if record is None or (user_id is not None and record.user_id != user_id):
        raise LookupError("Consent record not found.")
    if record.revoked_at is not None or not record.granted:
        raise ValueError("Consent record is already revoked or inactive.")

    record.granted = False
    record.revoked_at = revoked_at or datetime.now(timezone.utc)
    _audit_consent(db, action=AuditAction.CONSENT_REVOKED, record=record, actor_role=actor_role)
    db.commit()
    db.refresh(record)
    return record
