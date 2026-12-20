"""Assessment service: builds engine inputs from the database, stores snapshots and
derives profile progress. The rules themselves live in ``engine`` (pure functions)."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assessment import engine
from app.modules.assessment import rules_config as cfg
from app.modules.assessment.models import AssessmentSnapshot
from app.modules.assessment.schemas import (
    AssessmentResult,
    EvidenceInput,
    FinancialActivity,
    GroupProgress,
    ProfileConfidence,
    ProfileInput,
    ProfileProgress,
    Repayment,
    SnapshotDetail,
    SnapshotSummary,
)
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import SYSTEM_ACTOR_ROLE, record_audit_event
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence import service as evidence_service
from app.modules.evidence.categories import categories_for_segment, get_category
from app.modules.evidence.models import EvidenceRecord, EvidenceStatus
from app.modules.verification.models import EvidenceReview

GROUP_LABELS = {
    "INCOME": "Income",
    "COSTS": "Costs",
    "ACTIVITY": "Activity",
    "RECURRING": "Recurring obligations & repayments",
}


def today() -> date:
    return datetime.now(timezone.utc).date()


def build_inputs(db: Session, profile: BorrowerProfile) -> tuple[ProfileInput, list[EvidenceInput]]:
    records = list(
        db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.borrower_profile_id == profile.id,
                EvidenceRecord.status != EvidenceStatus.WITHDRAWN.value,
            )
        )
    )
    doc_counts = evidence_service.document_counts(db, [r.id for r in records])
    frozen_basis = {
        evidence_id: basis
        for evidence_id, basis in db.execute(
            select(EvidenceReview.evidence_id, EvidenceReview.evidence_basis).where(
                EvidenceReview.evidence_id.in_([r.id for r in records])
            )
        )
    } if records else {}
    evidence = []
    for r in records:
        definition = get_category(r.category)
        basis = frozen_basis.get(r.id) or ("DOCUMENT_SUPPORTED" if doc_counts.get(r.id) else "SELF_DECLARED")
        evidence.append(
            EvidenceInput(
                id=r.id,
                category=r.category,
                group=definition.group.value if definition else "OTHER",
                flow_role=r.flow_role,
                status=r.status,
                period_start=r.period_start,
                period_end=r.period_end,
                amount=r.amount,
                details=r.details,
                evidence_basis=basis,
            )
        )
    profile_input = ProfileInput(
        segment=profile.segment,
        entity_name=profile.entity_name,
        state=profile.state,
        district=profile.district,
        primary_activity=profile.primary_activity,
        years_active=profile.years_active,
        segment_details=profile.segment_details or {},
    )
    return profile_input, evidence


def compute(db: Session, profile: BorrowerProfile, as_of: date | None = None) -> AssessmentResult:
    profile_input, evidence = build_inputs(db, profile)
    return engine.assess(profile_input, evidence, as_of or today())


def result_hash(result: AssessmentResult) -> str:
    """Hash of the substantive result. Dates of calculation are excluded so the same
    evidence state on a different day is not stored again as a 'new' result."""
    payload = result.model_dump(mode="json", exclude={"as_of"})
    payload["financial_activity"].pop("window_start", None)
    payload["financial_activity"].pop("window_end", None)
    payload["financial_activity"].pop("monthly", None)  # month labels shift with the date
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def record_snapshot_if_changed(
    db: Session,
    profile: BorrowerProfile,
    *,
    trigger: str,
    trigger_review_id: uuid.UUID | None = None,
) -> AssessmentSnapshot | None:
    """Store a snapshot inside the caller's transaction, unless the result is unchanged."""
    result = compute(db, profile)
    digest = result_hash(result)
    latest = db.scalar(
        select(AssessmentSnapshot)
        .where(AssessmentSnapshot.borrower_profile_id == profile.id)
        .order_by(AssessmentSnapshot.created_at.desc(), AssessmentSnapshot.id.desc())
        .limit(1)
    )
    if latest is not None and latest.result_hash == digest:
        return None
    dumped = result.model_dump(mode="json")
    snapshot = AssessmentSnapshot(
        id=uuid.uuid4(),
        borrower_profile_id=profile.id,
        calculation_version=result.calculation_version,
        rules_config_hash=result.rules_config_hash,
        window_start=result.financial_activity.window_start,
        window_end=result.financial_activity.window_end,
        profile_confidence_band=result.profile_confidence.band,
        profile_confidence_points=result.profile_confidence.points,
        profile_confidence_breakdown=dumped["profile_confidence"],
        financial_activity_status=result.financial_activity.status,
        financial_activity=dumped["financial_activity"],
        repayment_status=result.repayment.status,
        repayment=dumped["repayment"],
        explanations=dumped["explanations"],
        evidence_refs=dumped["evidence_refs"],
        result_hash=digest,
        trigger=trigger,
        trigger_review_id=trigger_review_id,
    )
    db.add(snapshot)
    record_audit_event(
        db,
        action=AuditAction.ASSESSMENT_SNAPSHOT_CREATED,
        entity_type=AuditEntityType.ASSESSMENT_SNAPSHOT,
        entity_id=snapshot.id,
        actor_user_id=None,
        actor_role=SYSTEM_ACTOR_ROLE,
        subject_user_id=profile.user_id,
        details={
            "trigger": trigger,
            "calculation_version": result.calculation_version,
            "profile_confidence_band": result.profile_confidence.band,
            "financial_activity_status": result.financial_activity.status,
        },
    )
    return snapshot


def _summary(s: AssessmentSnapshot) -> SnapshotSummary:
    return SnapshotSummary(
        id=s.id,
        created_at=s.created_at,
        calculation_version=s.calculation_version,
        profile_confidence_band=s.profile_confidence_band,
        profile_confidence_points=s.profile_confidence_points,
        financial_activity_status=s.financial_activity_status,
        repayment_status=s.repayment_status,
        trigger=s.trigger,
    )


def list_snapshots(db: Session, profile: BorrowerProfile) -> list[SnapshotSummary]:
    rows = db.scalars(
        select(AssessmentSnapshot)
        .where(AssessmentSnapshot.borrower_profile_id == profile.id)
        .order_by(AssessmentSnapshot.created_at.desc(), AssessmentSnapshot.id.desc())
    )
    return [_summary(s) for s in rows]


def get_snapshot(db: Session, profile: BorrowerProfile, snapshot_id: uuid.UUID) -> SnapshotDetail | None:
    s = db.get(AssessmentSnapshot, snapshot_id)
    if s is None or s.borrower_profile_id != profile.id:
        return None
    result = AssessmentResult(
        as_of=s.window_end,
        calculation_version=s.calculation_version,
        rules_config_hash=s.rules_config_hash,
        disclaimer=cfg.DISCLAIMER,
        profile_confidence=ProfileConfidence.model_validate(s.profile_confidence_breakdown),
        financial_activity=FinancialActivity.model_validate(s.financial_activity),
        repayment=Repayment.model_validate(s.repayment),
        explanations=s.explanations,
        evidence_refs=s.evidence_refs,
    )
    return SnapshotDetail(**_summary(s).model_dump(), result=result)


def progress(db: Session, profile: BorrowerProfile, *, consent_active: bool) -> ProfileProgress:
    profile_input, evidence = build_inputs(db, profile)
    as_of = today()
    info = engine.group_progress(profile_input, evidence, as_of)
    missing = engine.missing_profile_fields(profile_input)
    counts = {status.value: 0 for status in EvidenceStatus}
    for status_value, in db.execute(
        select(EvidenceRecord.status).where(EvidenceRecord.borrower_profile_id == profile.id)
    ):
        counts[status_value] += 1

    by_group: dict[str, list[str]] = {}
    for definition in categories_for_segment(profile.segment):
        by_group.setdefault(definition.group.value, []).append(definition.label)

    groups = [
        GroupProgress(
            group=group,
            label=GROUP_LABELS[group],
            verified=info[group]["verified"],
            pending=info[group]["pending"],
            covered=info[group]["covered"],
            fresh=info[group]["fresh"],
            suggested_categories=by_group.get(group, [])[:3],
        )
        for group in cfg.COVERAGE_GROUPS
    ]

    steps: list[str] = []
    if not consent_active:
        steps.append("Restore core processing consent to add evidence and see a new assessment.")
    if missing:
        steps.append(f"Complete your profile: add {', '.join(missing)}.")
    for g in groups:
        if not g.covered and g.pending == 0:
            steps.append(f"Add {g.label.lower()} evidence, for example {' or '.join(g.suggested_categories[:2]).lower()}.")
        elif g.covered and not g.fresh:
            steps.append(f"Add recent {g.label.lower()} evidence; your latest verified entry is no longer fresh.")
    if counts["PENDING"]:
        steps.append(f"{counts['PENDING']} entr{'y is' if counts['PENDING'] == 1 else 'ies are'} waiting for administrator review.")
    if any(e.status == "VERIFIED" and e.evidence_basis == "SELF_DECLARED" for e in evidence):
        steps.append("Attach supporting documents to future entries: document-supported evidence raises confidence more.")
    if counts["REJECTED"]:
        steps.append("Review rejected entries and resubmit corrected versions where you can.")

    band = None
    if consent_active:
        band = engine.assess(profile_input, evidence, as_of).profile_confidence.band
    return ProfileProgress(
        profile_fields_filled=len(engine.PROFILE_FIELDS) - len(missing),
        profile_fields_total=len(engine.PROFILE_FIELDS),
        missing_profile_fields=missing,
        counts=counts,
        groups=groups,
        profile_confidence_band=band,
        next_steps=steps or ["Your profile is in good shape. Keep adding recent evidence as it happens."],
        consent_active=consent_active,
    )
