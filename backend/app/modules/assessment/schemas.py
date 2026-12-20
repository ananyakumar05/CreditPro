"""Assessment inputs and outputs.

Profile Confidence and Financial Activity are deliberately separate objects and are
never combined into a single number.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Engine inputs (plain data; no database access inside the engine)
# ---------------------------------------------------------------------------


class ProfileInput(BaseModel):
    segment: Literal["FARMER", "STARTUP"]
    entity_name: str | None
    state: str | None
    district: str | None
    primary_activity: str | None
    years_active: int | None
    segment_details: dict[str, Any]


class EvidenceInput(BaseModel):
    id: uuid.UUID
    category: str
    group: str
    flow_role: str
    status: Literal["PENDING", "VERIFIED", "REJECTED", "WITHDRAWN"]
    period_start: date
    period_end: date
    amount: Decimal | None
    details: dict[str, Any]
    evidence_basis: Literal["SELF_DECLARED", "DOCUMENT_SUPPORTED"]


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


class ConfidenceComponent(BaseModel):
    key: str
    label: str
    points: float
    max_points: int
    explanation: str


class ProfileConfidence(BaseModel):
    band: Literal["LOW", "MEDIUM", "HIGH"]
    points: int
    max_points: int = 100
    components: list[ConfidenceComponent]
    summary: str


class PeriodAmount(BaseModel):
    period: str  # "2026-11" for months, "KHARIF 2026" for seasons
    inflow: Decimal
    outflow: Decimal


class Regularity(BaseModel):
    label: Literal["REGULAR", "VARIABLE", "IRREGULAR", "INSUFFICIENT_DATA"]
    basis: Literal["MONTHLY", "SEASONAL"]
    explanation: str
    metrics: dict[str, Any]


class Obligations(BaseModel):
    entries: int
    months_observed: int
    total_paid: Decimal
    caveat: str


class FinancialActivity(BaseModel):
    status: Literal["AVAILABLE", "INSUFFICIENT_VERIFIED_EVIDENCE"]
    window_start: date
    window_end: date
    total_inflows: Decimal | None
    operating_outflows: Decimal
    obligations_paid: Decimal
    repayments_paid: Decimal
    total_outflows: Decimal
    net_surplus: Decimal | None
    regularity: Regularity
    monthly: list[PeriodAmount]
    seasonal: list[PeriodAmount] | None
    obligations: Obligations
    summary: str


class Repayment(BaseModel):
    status: Literal["UNAVAILABLE", "OBSERVED"]
    payments_recorded: int
    on_or_before_due: int
    after_due: int
    explanation: str


class Explanation(BaseModel):
    topic: Literal["PROFILE_CONFIDENCE", "FINANCIAL_ACTIVITY", "REPAYMENT", "GENERAL"]
    text: str


class EvidenceRef(BaseModel):
    id: uuid.UUID
    category: str
    status: str
    evidence_basis: str


class AssessmentResult(BaseModel):
    as_of: date
    calculation_version: str
    rules_config_hash: str
    disclaimer: str
    profile_confidence: ProfileConfidence
    financial_activity: FinancialActivity
    repayment: Repayment
    explanations: list[Explanation]
    evidence_refs: list[EvidenceRef]


class SnapshotSummary(BaseModel):
    id: uuid.UUID
    created_at: datetime
    calculation_version: str
    profile_confidence_band: str
    profile_confidence_points: int
    financial_activity_status: str
    repayment_status: str
    trigger: str


class SnapshotDetail(SnapshotSummary):
    result: AssessmentResult


class AdminAssessmentView(BaseModel):
    live: AssessmentResult | None
    live_unavailable_reason: str | None
    snapshots: list[SnapshotSummary]


# ---------------------------------------------------------------------------
# Profile progress
# ---------------------------------------------------------------------------


class GroupProgress(BaseModel):
    group: str
    label: str
    verified: int
    pending: int
    covered: bool
    fresh: bool
    suggested_categories: list[str]


class ProfileProgress(BaseModel):
    profile_fields_filled: int
    profile_fields_total: int
    missing_profile_fields: list[str]
    counts: dict[str, int]
    groups: list[GroupProgress]
    profile_confidence_band: Literal["LOW", "MEDIUM", "HIGH"] | None
    next_steps: list[str]
    consent_active: bool
