from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssessmentSnapshot(Base):
    """A dated, reproducible copy of an assessment result.

    Written inside the verification-decision transaction when the result changes
    (de-duplicated by ``result_hash``). Profile Confidence and Financial Activity are
    stored in separate columns; they are never combined into one value.
    """

    __tablename__ = "assessment_snapshots"
    __table_args__ = (
        CheckConstraint("profile_confidence_band IN ('LOW', 'MEDIUM', 'HIGH')", name="band_valid"),
        CheckConstraint(
            "profile_confidence_points BETWEEN 0 AND 100", name="confidence_points_range"
        ),
        CheckConstraint(
            "financial_activity_status IN ('AVAILABLE', 'INSUFFICIENT_VERIFIED_EVIDENCE')",
            name="financial_status_valid",
        ),
        CheckConstraint("repayment_status IN ('UNAVAILABLE', 'OBSERVED')", name="repayment_status_valid"),
        Index("ix_assessment_snapshots_profile_created", "borrower_profile_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    borrower_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("borrower_profiles.id", ondelete="CASCADE"), nullable=False
    )
    calculation_version: Mapped[str] = mapped_column(String(20), nullable=False)
    rules_config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    profile_confidence_band: Mapped[str] = mapped_column(String(10), nullable=False)
    profile_confidence_points: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    profile_confidence_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    financial_activity_status: Mapped[str] = mapped_column(String(40), nullable=False)
    financial_activity: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    repayment_status: Mapped[str] = mapped_column(String(20), nullable=False)
    repayment: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    explanations: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    evidence_refs: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    result_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger: Mapped[str] = mapped_column(String(30), nullable=False)
    trigger_review_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidence_reviews.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
