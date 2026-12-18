from __future__ import annotations

import uuid
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.modules.auth.models import User


class BorrowerSegment(StrEnum):
    """Supported borrower segments (extensible for future segments)."""

    FARMER = "FARMER"
    STARTUP = "STARTUP"


class BorrowerProfile(TimestampMixin, Base):
    """Borrower profile supporting initial segments and extensible segment metadata."""

    __tablename__ = "borrower_profiles"
    __table_args__ = (
        CheckConstraint(
            "segment IN ('FARMER', 'STARTUP')",
            name="segment_valid",
        ),
        CheckConstraint(
            "years_active IS NULL OR years_active >= 0",
            name="years_active_non_negative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    segment: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_name: Mapped[str] = mapped_column(String(200), nullable=False)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    primary_activity: Mapped[str | None] = mapped_column(String(255), nullable=True)
    years_active: Mapped[int | None] = mapped_column(Integer, nullable=True)
    segment_details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    user: Mapped[User] = relationship(back_populates="borrower_profile")

    @validates("segment")
    def _validate_segment(self, _key: str, value: str) -> str:
        normalized = value.strip().upper() if isinstance(value, str) else value
        return BorrowerSegment(normalized).value
