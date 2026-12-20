from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditAction(StrEnum):
    """Audited actions. New modules add their actions here."""

    USER_REGISTERED = "USER_REGISTERED"
    ADMIN_CREATED = "ADMIN_CREATED"
    CONSENT_GRANTED = "CONSENT_GRANTED"
    CONSENT_DECLINED = "CONSENT_DECLINED"
    CONSENT_REVOKED = "CONSENT_REVOKED"
    PROFILE_CREATED = "PROFILE_CREATED"
    PROFILE_UPDATED = "PROFILE_UPDATED"
    EVIDENCE_SUBMITTED = "EVIDENCE_SUBMITTED"
    EVIDENCE_UPDATED = "EVIDENCE_UPDATED"
    EVIDENCE_WITHDRAWN = "EVIDENCE_WITHDRAWN"
    DOCUMENT_UPLOADED = "DOCUMENT_UPLOADED"
    DOCUMENT_DELETED = "DOCUMENT_DELETED"
    DOCUMENT_DOWNLOADED = "DOCUMENT_DOWNLOADED"
    EVIDENCE_RESUBMITTED = "EVIDENCE_RESUBMITTED"
    EVIDENCE_VERIFIED = "EVIDENCE_VERIFIED"
    EVIDENCE_REJECTED = "EVIDENCE_REJECTED"
    ASSESSMENT_SNAPSHOT_CREATED = "ASSESSMENT_SNAPSHOT_CREATED"


class AuditEntityType(StrEnum):
    USER = "user"
    CONSENT_RECORD = "consent_record"
    BORROWER_PROFILE = "borrower_profile"
    EVIDENCE_RECORD = "evidence_record"
    EVIDENCE_DOCUMENT = "evidence_document"
    ASSESSMENT_SNAPSHOT = "assessment_snapshot"


class AuditLog(Base):
    """Append-only audit trail.

    Rows are only ever inserted: a database trigger rejects UPDATE and DELETE.
    Actor and subject IDs are deliberately *not* foreign keys, so audit history
    survives account deletion and never blocks it.
    ``details`` must contain non-sensitive metadata only (no passwords, tokens,
    document contents or free-text personal data).
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_subject_occurred", "subject_user_id", "occurred_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    subject_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
