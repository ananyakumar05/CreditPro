from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Amount = Decimal


class _EvidenceFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    period_start: date
    period_end: date
    amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("description")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return value or None


class EvidenceCreateRequest(_EvidenceFields):
    category: str = Field(min_length=2, max_length=60)


class EvidenceUpdateRequest(_EvidenceFields):
    """Edits keep the original category; withdraw and resubmit to change it."""


class FieldOption(BaseModel):
    value: str
    label: str


class FieldSpec(BaseModel):
    name: str
    label: str
    type: Literal["text", "integer", "number", "date", "select", "boolean", "evidence_ref"]
    required: bool
    default: Any | None = None
    options: list[FieldOption] | None = None
    ref_category: str | None = None
    min: float | None = None
    max: float | None = None
    min_length: int | None = None
    max_length: int | None = None


class CategorySpec(BaseModel):
    code: str
    label: str
    description: str
    flow_role: str
    flow_role_explanation: str
    group: str
    amount_required: bool
    amount_label: str
    period_hint: str
    allows_future_period_end: bool
    details_version: int
    fields: list[FieldSpec]


class LinkedEvidenceSummary(BaseModel):
    id: uuid.UUID
    category: str
    title: str
    amount: Decimal | None
    status: str


class InvoicePaymentSummary(BaseModel):
    """For SALES_INVOICE entries: customer payments the borrower linked to it."""

    linked_payments: list[LinkedEvidenceSummary]
    linked_amount: Decimal
    coverage: Literal["NO_LINKED_PAYMENTS", "PARTLY_PAID", "FULLY_PAID"]
    note: str


class DocumentResponse(BaseModel):
    id: uuid.UUID
    evidence_id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime
    possible_duplicate: bool = False


class ReviewOutcome(BaseModel):
    """The administrator's decision as shown to the borrower (reviewer identity not shown)."""

    decision: Literal["VERIFIED", "REJECTED"]
    reason_code: str | None
    reason_label: str | None
    note: str | None
    evidence_basis: Literal["SELF_DECLARED", "DOCUMENT_SUPPORTED"]
    decided_at: datetime


class EvidenceResponse(BaseModel):
    id: uuid.UUID
    borrower_profile_id: uuid.UUID
    category: str
    category_label: str
    flow_role: str
    title: str
    description: str | None
    period_start: date
    period_end: date
    amount: Decimal | None
    currency: str
    details: dict[str, Any]
    details_schema_version: int
    status: str
    evidence_basis: Literal["SELF_DECLARED", "DOCUMENT_SUPPORTED"]
    document_count: int
    resubmission_of_id: uuid.UUID | None
    submitted_at: datetime
    status_changed_at: datetime
    updated_at: datetime
    can_edit: bool
    can_withdraw: bool
    can_resubmit: bool = False
    resubmitted_as_id: uuid.UUID | None = None
    review: ReviewOutcome | None = None
    linked_invoice: LinkedEvidenceSummary | None = None
    invoice_payments: InvoicePaymentSummary | None = None
    documents: list[DocumentResponse] | None = None
