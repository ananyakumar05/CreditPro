from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReviewDecision(StrEnum):
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class RejectionReason(StrEnum):
    DOCUMENT_UNREADABLE = "DOCUMENT_UNREADABLE"
    DOCUMENT_DOES_NOT_MATCH_ENTRY = "DOCUMENT_DOES_NOT_MATCH_ENTRY"
    AMOUNT_OR_PERIOD_INCONSISTENT = "AMOUNT_OR_PERIOD_INCONSISTENT"
    NOT_RELEVANT_TO_SEGMENT = "NOT_RELEVANT_TO_SEGMENT"
    DUPLICATE_SUBMISSION = "DUPLICATE_SUBMISSION"
    INSUFFICIENT_DETAIL = "INSUFFICIENT_DETAIL"
    OTHER = "OTHER"


REJECTION_REASON_LABELS: dict[RejectionReason, str] = {
    RejectionReason.DOCUMENT_UNREADABLE: "Document is unreadable",
    RejectionReason.DOCUMENT_DOES_NOT_MATCH_ENTRY: "Document does not match the entry",
    RejectionReason.AMOUNT_OR_PERIOD_INCONSISTENT: "Amount or period is inconsistent",
    RejectionReason.NOT_RELEVANT_TO_SEGMENT: "Not relevant to this borrower's segment",
    RejectionReason.DUPLICATE_SUBMISSION: "Duplicate submission",
    RejectionReason.INSUFFICIENT_DETAIL: "Not enough detail to verify",
    RejectionReason.OTHER: "Other (see note)",
}


class EvidenceReview(Base):
    """The single, final administrator decision on an evidence entry.

    Decided entries are locked, so there is at most one review per entry. The
    evidence basis (document-supported or self-declared) is frozen at decision time.
    These decisions are evidence-quality labels, not credit-outcome labels.
    """

    __tablename__ = "evidence_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('VERIFIED', 'REJECTED')", name="decision_valid"),
        CheckConstraint(
            "evidence_basis IN ('DOCUMENT_SUPPORTED', 'SELF_DECLARED')", name="basis_valid"
        ),
        CheckConstraint(
            "decision = 'VERIFIED' OR (reason_code IS NOT NULL AND note IS NOT NULL "
            "AND length(btrim(note)) > 0)",
            name="rejection_needs_reason_and_note",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidence_records.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_basis: Mapped[str] = mapped_column(String(20), nullable=False)
    document_count_at_review: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
