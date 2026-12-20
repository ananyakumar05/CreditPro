from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.auth.schemas import ConsentRecordResponse
from app.modules.borrowers.schemas import BorrowerProfileResponse
from app.modules.evidence.schemas import EvidenceResponse, LinkedEvidenceSummary, ReviewOutcome
from app.modules.verification.models import RejectionReason


class VerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    note: str | None = Field(default=None, max_length=2000)

    @field_validator("note")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return value or None


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason_code: RejectionReason
    note: str = Field(min_length=5, max_length=2000)


class RejectionReasonOption(BaseModel):
    code: str
    label: str


class BorrowerSummary(BaseModel):
    profile_id: uuid.UUID
    user_id: uuid.UUID
    entity_name: str
    segment: str
    state: str | None
    district: str | None
    full_name: str
    email: str
    is_synthetic: bool
    consent_active: bool


class StatusCounts(BaseModel):
    PENDING: int = 0
    VERIFIED: int = 0
    REJECTED: int = 0
    WITHDRAWN: int = 0


class AdminReviewInfo(ReviewOutcome):
    reviewer_email: str | None


class AdminEvidenceResponse(BaseModel):
    evidence: EvidenceResponse
    borrower: BorrowerSummary
    review: AdminReviewInfo | None
    review_paused: bool
    original_entry: LinkedEvidenceSummary | None = None
    original_review: AdminReviewInfo | None = None


class QueueItem(BaseModel):
    evidence_id: uuid.UUID
    title: str
    category: str
    category_label: str
    flow_role: str
    amount: Decimal | None
    period_start: date
    period_end: date
    submitted_at: datetime
    document_count: int
    evidence_basis: Literal["SELF_DECLARED", "DOCUMENT_SUPPORTED"]
    is_resubmission: bool
    borrower: BorrowerSummary
    review_paused: bool


class QueuePage(BaseModel):
    items: list[QueueItem]
    total: int
    limit: int
    offset: int


class BorrowerListItem(BaseModel):
    borrower: BorrowerSummary
    counts: StatusCounts
    last_submitted_at: datetime | None


class BorrowerListPage(BaseModel):
    items: list[BorrowerListItem]
    total: int
    limit: int
    offset: int


class BorrowerDetail(BaseModel):
    borrower: BorrowerSummary
    profile: BorrowerProfileResponse
    consents: list[ConsentRecordResponse]
    counts: StatusCounts
    account_created_at: datetime
