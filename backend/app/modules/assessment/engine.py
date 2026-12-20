"""Transparent rule-based assessment engine (pure functions, no database access).

Two independent outputs:

* Profile Confidence: how complete, consistent, verified and recent the evidence is.
  Missing evidence lowers confidence only; it is never treated as financial risk.
* Financial Activity: what VERIFIED cash evidence shows (inflows, outflows, surplus,
  regularity). Pending, rejected and withdrawn entries never affect it. Invoices and
  summaries are never added to totals.

Repayment behaviour is reported separately and is UNAVAILABLE (not negative) when no
verified repayment evidence exists.
"""

from __future__ import annotations

import calendar
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.modules.assessment import rules_config as cfg
from app.modules.assessment.schemas import (
    AssessmentResult,
    ConfidenceComponent,
    EvidenceInput,
    EvidenceRef,
    Explanation,
    FinancialActivity,
    Obligations,
    PeriodAmount,
    ProfileConfidence,
    ProfileInput,
    Regularity,
    Repayment,
)

ZERO = Decimal("0")
CENT = Decimal("0.01")
GROUP_LABELS = {
    "INCOME": "Income",
    "COSTS": "Costs",
    "ACTIVITY": "Activity",
    "RECURRING": "Recurring obligations & repayments",
}
FARM_INCOME_CATEGORIES = ("PRODUCE_SALE", "OTHER_FARM_INCOME")


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Dates, months and seasons
# ---------------------------------------------------------------------------


def _overlaps(start: date, end: date, w_start: date, w_end: date) -> bool:
    return start <= w_end and end >= w_start


def _months_between(start: date, end: date) -> list[str]:
    months, year, month = [], start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return months


def _allocate_by_month(amount: Decimal, start: date, end: date, w_start: date, w_end: date) -> dict[str, Decimal]:
    """Spread an amount evenly over its days; keep only the share that falls inside the window."""
    total_days = (end - start).days + 1
    lo, hi = max(start, w_start), min(end, w_end)
    allocation: dict[str, Decimal] = defaultdict(lambda: ZERO)
    if lo > hi:
        return {}
    day = lo
    while day <= hi:
        month_end = date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])
        chunk_end = min(month_end, hi)
        days = (chunk_end - day).days + 1
        allocation[f"{day.year:04d}-{day.month:02d}"] += amount * Decimal(days) / Decimal(total_days)
        day = chunk_end + timedelta(days=1)
    return dict(allocation)


@dataclass(frozen=True)
class Season:
    name: str
    label: str
    start: date
    end: date


def _calendar_seasons(around: date) -> list[Season]:
    seasons: list[Season] = []
    for year in range(around.year - 2, around.year + 2):
        k_from, k_to = cfg.DEFAULT_SEASONS["KHARIF"]
        seasons.append(Season("KHARIF", f"Kharif {year}", date(year, k_from, 1), date(year, k_to, calendar.monthrange(year, k_to)[1])))
        r_from, r_to = cfg.DEFAULT_SEASONS["RABI"]
        seasons.append(Season("RABI", f"Rabi {year}-{str(year + 1)[-2:]}", date(year, r_from, 1), date(year + 1, r_to, calendar.monthrange(year + 1, r_to)[1])))
        z_from, z_to = cfg.DEFAULT_SEASONS["ZAID"]
        seasons.append(Season("ZAID", f"Zaid {year}", date(year, z_from, 1), date(year, z_to, calendar.monthrange(year, z_to)[1])))
    return sorted(seasons, key=lambda s: s.start)


_SEASON_PRIORITY = {"KHARIF": 0, "RABI": 1, "ZAID": 2}


def _season_label(entry: EvidenceInput) -> str | None:
    """Season of a farm entry: its stated season if given, otherwise by the period midpoint."""
    midpoint = entry.period_start + (entry.period_end - entry.period_start) / 2
    stated = entry.details.get("season")
    candidates = [s for s in _calendar_seasons(midpoint) if s.start <= midpoint <= s.end]
    if stated in _SEASON_PRIORITY:
        named = [s for s in candidates if s.name == stated]
        if named:
            return named[0].label
        # Stated season does not contain the midpoint: use the nearest season of that name.
        same = [s for s in _calendar_seasons(midpoint) if s.name == stated]
        return min(same, key=lambda s: abs((s.start - midpoint).days)).label
    if not candidates:
        return None
    return sorted(candidates, key=lambda s: _SEASON_PRIORITY[s.name])[0].label


def _seasonal_threshold(as_of: date, verified: list[EvidenceInput]) -> tuple[date, str]:
    """Earliest date a SEASONAL record may end on and still be fresh, and the source used.

    A farmer's own verified crop cycles define the seasons when recent ones exist
    (clarification 2); otherwise the default calendar seasons apply.
    """
    cycles = sorted(
        (e for e in verified if e.category == "CROP_CYCLE" and e.period_start <= as_of),
        key=lambda e: e.period_start,
    )
    if cycles and (as_of - max(c.period_end for c in cycles)).days <= cfg.CROP_CYCLE_STALE_DAYS:
        threshold = cycles[-2].period_start if len(cycles) >= 2 else cycles[-1].period_start
        return threshold, "your verified crop cycles"
    seasons = _calendar_seasons(as_of)
    current = max((s for s in seasons if s.start <= as_of <= s.end), key=lambda s: s.start)
    previous = max((s for s in seasons if s.end < current.start), key=lambda s: s.end)
    return previous.start, "default calendar seasons (Kharif, Rabi, Zaid)"


def _is_fresh(entry: EvidenceInput, segment: str, as_of: date, seasonal_from: date) -> bool:
    rule = cfg.freshness_rule(segment, entry.category)
    if rule.kind == "SEASONAL":
        return entry.period_end >= seasonal_from
    return (as_of - min(entry.period_end, as_of)).days <= (rule.days or 0)


# ---------------------------------------------------------------------------
# Profile Confidence
# ---------------------------------------------------------------------------

PROFILE_FIELDS = ("entity_name", "state", "district", "primary_activity", "years_active", "segment_details")
PROFILE_FIELD_LABELS = {
    "entity_name": "entity name",
    "state": "state",
    "district": "district",
    "primary_activity": "primary activity / sector",
    "years_active": "years active",
    "segment_details": "segment details",
}


def missing_profile_fields(profile: ProfileInput) -> list[str]:
    missing = []
    for field in PROFILE_FIELDS:
        value = getattr(profile, field)
        if value is None or value == "" or value == {}:
            missing.append(PROFILE_FIELD_LABELS[field])
    return missing


def _band(points: int) -> str:
    if points >= cfg.BAND_HIGH_FROM:
        return "HIGH"
    if points >= cfg.BAND_MEDIUM_FROM:
        return "MEDIUM"
    return "LOW"


def _profile_confidence(
    profile: ProfileInput,
    in_window: list[EvidenceInput],
    verified: list[EvidenceInput],
    as_of: date,
    seasonal_from: date,
    seasonal_source: str,
) -> tuple[ProfileConfidence, dict[str, dict]]:
    w = cfg.WEIGHTS
    components: list[ConfidenceComponent] = []

    # 1. Profile completeness
    missing = missing_profile_fields(profile)
    filled = len(PROFILE_FIELDS) - len(missing)
    components.append(
        ConfidenceComponent(
            key="profile_completeness",
            label="Profile completeness",
            points=round(w["profile_completeness"] * filled / len(PROFILE_FIELDS), 1),
            max_points=w["profile_completeness"],
            explanation=(
                "All profile fields are filled in."
                if not missing
                else f"{filled} of {len(PROFILE_FIELDS)} profile fields filled. Add: {', '.join(missing)}."
            ),
        )
    )

    # 2. Evidence coverage by group
    group_info: dict[str, dict] = {}
    for group in cfg.COVERAGE_GROUPS:
        group_verified = [e for e in verified if e.group == group]
        group_info[group] = {
            "verified": len(group_verified),
            "pending": sum(1 for e in in_window if e.group == group and e.status == "PENDING"),
            "covered": bool(group_verified),
            "fresh": False,
        }
    covered = [g for g, info in group_info.items() if info["covered"]]
    per_group = w["evidence_coverage"] / len(cfg.COVERAGE_GROUPS)
    uncovered_labels = [GROUP_LABELS[g] for g in cfg.COVERAGE_GROUPS if g not in covered]
    components.append(
        ConfidenceComponent(
            key="evidence_coverage",
            label="Evidence coverage",
            points=round(per_group * len(covered), 1),
            max_points=w["evidence_coverage"],
            explanation=(
                f"Verified evidence covers {len(covered)} of {len(cfg.COVERAGE_GROUPS)} areas."
                + (f" Missing: {', '.join(uncovered_labels)}." if uncovered_labels else "")
                + " Missing areas lower confidence only; they are not treated as negative financial behaviour."
            ),
        )
    )

    # 3. Verification quality
    decided_or_pending = [e for e in in_window if e.status in ("VERIFIED", "REJECTED", "PENDING")]
    n_verified = sum(1 for e in decided_or_pending if e.status == "VERIFIED")
    n_rejected = sum(1 for e in decided_or_pending if e.status == "REJECTED")
    n_pending = sum(1 for e in decided_or_pending if e.status == "PENDING")
    share = n_verified / len(decided_or_pending) if decided_or_pending else 0.0
    components.append(
        ConfidenceComponent(
            key="verification_quality",
            label="Verification",
            points=round(w["verification_quality"] * share, 1),
            max_points=w["verification_quality"],
            explanation=(
                "No evidence submitted in the last 12 months yet."
                if not decided_or_pending
                else f"{n_verified} verified, {n_pending} pending and {n_rejected} rejected in the last 12 months. "
                "Pending entries add to this once an administrator verifies them."
            ),
        )
    )

    # 4. Document support
    if verified:
        weight = sum(1.0 if e.evidence_basis == "DOCUMENT_SUPPORTED" else cfg.SELF_DECLARED_WEIGHT for e in verified)
        doc_share = weight / len(verified)
        n_docs = sum(1 for e in verified if e.evidence_basis == "DOCUMENT_SUPPORTED")
        doc_text = (
            f"{n_docs} of {len(verified)} verified entries are document-supported. "
            "Verified self-declared entries count half."
        )
    else:
        doc_share, doc_text = 0.0, "No verified evidence yet."
    components.append(
        ConfidenceComponent(
            key="document_support",
            label="Document support",
            points=round(w["document_support"] * doc_share, 1),
            max_points=w["document_support"],
            explanation=doc_text,
        )
    )

    # 5. Freshness of each covered group
    stale_labels = []
    for group in covered:
        latest = max((e for e in verified if e.group == group), key=lambda e: e.period_end)
        group_info[group]["fresh"] = _is_fresh(latest, profile.segment, as_of, seasonal_from)
        if not group_info[group]["fresh"]:
            stale_labels.append(GROUP_LABELS[group])
    fresh_count = sum(1 for g in covered if group_info[g]["fresh"])
    # Scored against all coverage areas (not only covered ones) so sparse evidence is not over-rewarded.
    fresh_text = (
        "No verified evidence to check for freshness yet."
        if not covered
        else f"{fresh_count} of {len(cfg.COVERAGE_GROUPS)} areas have recent verified evidence."
        + (f" Update: {', '.join(stale_labels)}." if stale_labels else "")
    )
    if profile.segment == "FARMER":
        fresh_text += f" Seasonal evidence is judged against {seasonal_source}."
    components.append(
        ConfidenceComponent(
            key="freshness",
            label="Freshness",
            points=round(w["freshness"] * fresh_count / len(cfg.COVERAGE_GROUPS), 1),
            max_points=w["freshness"],
            explanation=fresh_text,
        )
    )

    # 6. Continuity over time
    if profile.segment == "FARMER":
        seasons = {label for e in verified if (label := _season_label(e))}
        ratio = min(1.0, len(seasons) / cfg.CONTINUITY_TARGET_SEASONS)
        cont_text = (
            f"Verified evidence spans {len(seasons)} agricultural season(s) in the last 12 months "
            f"(target {cfg.CONTINUITY_TARGET_SEASONS})."
        )
    else:
        months = set()
        for e in verified:
            months.update(_months_between(max(e.period_start, as_of - timedelta(days=cfg.WINDOW_DAYS)), min(e.period_end, as_of)))
        ratio = min(1.0, len(months) / cfg.CONTINUITY_TARGET_MONTHS)
        cont_text = f"Verified evidence covers {len(months)} of the last {cfg.CONTINUITY_TARGET_MONTHS} months."
    components.append(
        ConfidenceComponent(
            key="continuity",
            label="Continuity",
            points=round(w["continuity"] * ratio, 1),
            max_points=w["continuity"],
            explanation=cont_text,
        )
    )

    total = int(round(sum(c.points for c in components)))
    band = _band(total)
    summary = {
        "LOW": "Low profile confidence: there is not yet enough recent, verified evidence to build a strong profile.",
        "MEDIUM": "Medium profile confidence: the profile has a reasonable base of verified evidence with some gaps.",
        "HIGH": "High profile confidence: the profile is well supported by recent, verified evidence.",
    }[band]
    return (
        ProfileConfidence(band=band, points=total, components=components, summary=summary),
        group_info,
    )


# ---------------------------------------------------------------------------
# Financial Activity
# ---------------------------------------------------------------------------


def _sum(entries: Iterable[EvidenceInput], w_start: date, w_end: date) -> Decimal:
    total = ZERO
    for e in entries:
        if e.amount:
            total += sum(_allocate_by_month(e.amount, e.period_start, e.period_end, w_start, w_end).values(), ZERO)
    return _money(total)


def _monthly_series(verified: list[EvidenceInput], w_start: date, w_end: date) -> tuple[list[PeriodAmount], dict[str, Decimal]]:
    inflow: dict[str, Decimal] = defaultdict(lambda: ZERO)
    outflow: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for e in verified:
        if not e.amount:
            continue
        if e.flow_role == "CASH_INFLOW":
            target = inflow
        elif e.flow_role in ("CASH_OUTFLOW", "OBLIGATION", "REPAYMENT"):
            target = outflow
        else:
            continue
        for month, value in _allocate_by_month(e.amount, e.period_start, e.period_end, w_start, w_end).items():
            target[month] += value
    months = _months_between(w_start, w_end)
    series = [PeriodAmount(period=m, inflow=_money(inflow[m]), outflow=_money(outflow[m])) for m in months]
    return series, {m: inflow[m] for m in months}


def _seasonal_series(verified: list[EvidenceInput]) -> list[PeriodAmount]:
    inflow: dict[str, Decimal] = defaultdict(lambda: ZERO)
    outflow: dict[str, Decimal] = defaultdict(lambda: ZERO)
    order: dict[str, date] = {}
    for e in verified:
        if not e.amount or e.flow_role in ("ACTIVITY", "SUMMARY"):
            continue
        label = _season_label(e)
        if label is None:
            continue
        order.setdefault(label, e.period_start)
        order[label] = min(order[label], e.period_start)
        if e.flow_role == "CASH_INFLOW":
            inflow[label] += e.amount
        else:
            outflow[label] += e.amount
    return [
        PeriodAmount(period=label, inflow=_money(inflow[label]), outflow=_money(outflow[label]))
        for label in sorted(order, key=lambda k: order[k])
    ]


def _startup_regularity(monthly_inflow: dict[str, Decimal], verified: list[EvidenceInput], as_of: date) -> Regularity:
    inflow_entries = [e for e in verified if e.flow_role == "CASH_INFLOW" and e.amount]
    if not inflow_entries:
        return Regularity(label="INSUFFICIENT_DATA", basis="MONTHLY", explanation="No verified income evidence yet.", metrics={})
    first = min(e.period_start for e in inflow_entries)
    observed = [m for m in monthly_inflow if m >= f"{first.year:04d}-{first.month:02d}"]
    if len(observed) < cfg.MIN_MONTHS_FOR_REGULARITY:
        return Regularity(
            label="INSUFFICIENT_DATA",
            basis="MONTHLY",
            explanation=f"Verified income covers fewer than {cfg.MIN_MONTHS_FOR_REGULARITY} months, too short to judge regularity.",
            metrics={"months_observed": len(observed)},
        )
    values = [float(monthly_inflow[m]) for m in observed]
    with_income = sum(1 for v in values if v > 0)
    share = with_income / len(values)
    mean = statistics.fmean(values)
    cv = statistics.pstdev(values) / mean if mean > 0 else None
    if share >= cfg.REGULAR_MIN_SHARE and cv is not None and cv <= cfg.REGULAR_MAX_CV:
        label = "REGULAR"
    elif share >= cfg.VARIABLE_MIN_SHARE:
        label = "VARIABLE"
    else:
        label = "IRREGULAR"
    return Regularity(
        label=label,
        basis="MONTHLY",
        explanation=(
            f"Income was received in {with_income} of {len(values)} months since verified income began"
            + (f"; month-to-month variation (coefficient of variation) is {cv:.2f}." if cv is not None else ".")
        ),
        metrics={
            "months_observed": len(values),
            "months_with_income": with_income,
            "share_with_income": round(share, 2),
            "coefficient_of_variation": round(cv, 2) if cv is not None else None,
        },
    )


def _farmer_regularity(verified: list[EvidenceInput]) -> Regularity:
    cycles = [e for e in verified if e.category == "CROP_CYCLE" and e.details.get("outcome") in ("HARVESTED", "PARTIAL_LOSS")]
    failures = sum(1 for e in verified if e.category == "CROP_CYCLE" and e.details.get("outcome") == "CROP_FAILURE")
    income = [e for e in verified if e.category in FARM_INCOME_CATEGORIES]
    note = " Income concentrated around harvests is expected for farming and is not penalised."
    if not cycles:
        return Regularity(
            label="INSUFFICIENT_DATA",
            basis="SEASONAL",
            explanation="No completed, verified crop cycles yet, so seasonal regularity cannot be judged." + note,
            metrics={"completed_cycles": 0, "crop_failures": failures},
        )
    matched = 0
    for cycle in cycles:
        grace_end = cycle.period_end + timedelta(days=cfg.HARVEST_SALE_GRACE_DAYS)
        if any(_overlaps(i.period_start, i.period_end, cycle.period_start, grace_end) for i in income):
            matched += 1
    share = matched / len(cycles)
    label = "REGULAR" if share == 1 else "VARIABLE" if share >= 0.5 else "IRREGULAR"
    return Regularity(
        label=label,
        basis="SEASONAL",
        explanation=(
            f"Verified farm income follows {matched} of {len(cycles)} completed crop cycles."
            + note
            + (f" {failures} recorded crop failure(s) are not counted against regularity." if failures else "")
        ),
        metrics={"completed_cycles": len(cycles), "cycles_with_income": matched, "crop_failures": failures},
    )


def _obligation_months(entries: list[EvidenceInput], w_start: date, w_end: date) -> int:
    months = set()
    for e in entries:
        months.update(_months_between(max(e.period_start, w_start), min(e.period_end, w_end)))
    return len(months)


def _financial_activity(
    segment: str, verified: list[EvidenceInput], as_of: date, w_start: date
) -> FinancialActivity:
    inflows = [e for e in verified if e.flow_role == "CASH_INFLOW"]
    outflows = [e for e in verified if e.flow_role == "CASH_OUTFLOW"]
    obligations = [e for e in verified if e.flow_role == "OBLIGATION"]
    repayments = [e for e in verified if e.flow_role == "REPAYMENT"]

    total_in = _sum(inflows, w_start, as_of)
    operating = _sum(outflows, w_start, as_of)
    obligations_paid = _sum(obligations, w_start, as_of)
    repayments_paid = _sum(repayments, w_start, as_of)
    total_out = _money(operating + obligations_paid + repayments_paid)
    monthly, monthly_inflow = _monthly_series(verified, w_start, as_of)
    regularity = (
        _farmer_regularity(verified) if segment == "FARMER" else _startup_regularity(monthly_inflow, verified, as_of)
    )
    obligation_info = Obligations(
        entries=len(obligations),
        months_observed=_obligation_months(obligations, w_start, as_of),
        total_paid=obligations_paid,
        caveat="Paying bills and premiums consistently shows obligations being met, but does not by itself prove affordability.",
    )

    has_income = total_in > 0
    status = "AVAILABLE" if has_income else "INSUFFICIENT_VERIFIED_EVIDENCE"
    surplus = _money(total_in - total_out) if has_income else None
    if has_income:
        summary = (
            f"Verified evidence over the last 12 months shows ₹{total_in:,.2f} received and ₹{total_out:,.2f} spent "
            f"(including recurring obligations and repayments). These figures reflect only verified entries and may "
            "not cover all of your activity."
        )
    else:
        summary = (
            "There is not enough verified income evidence to describe financial activity yet. "
            "This is not treated as negative; add and verify income evidence to build this picture."
        )
    return FinancialActivity(
        status=status,
        window_start=w_start,
        window_end=as_of,
        total_inflows=total_in if has_income else None,
        operating_outflows=operating,
        obligations_paid=obligations_paid,
        repayments_paid=repayments_paid,
        total_outflows=total_out,
        net_surplus=surplus,
        regularity=regularity,
        monthly=monthly,
        seasonal=_seasonal_series(verified) if segment == "FARMER" else None,
        obligations=obligation_info,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Repayment
# ---------------------------------------------------------------------------


def _repayment(verified: list[EvidenceInput]) -> Repayment:
    payments = [e for e in verified if e.flow_role == "REPAYMENT"]
    if not payments:
        return Repayment(
            status="UNAVAILABLE",
            payments_recorded=0,
            on_or_before_due=0,
            after_due=0,
            explanation=(
                "No verified repayment history. This is shown as unavailable and is not treated as negative; "
                "many first-time borrowers have no repayment history."
            ),
        )
    on_time = 0
    for p in payments:
        due = p.details.get("due_date")
        paid = p.details.get("paid_date") or p.period_end.isoformat()
        if due and str(paid) <= str(due):
            on_time += 1
    late = len(payments) - on_time
    return Repayment(
        status="OBSERVED",
        payments_recorded=len(payments),
        on_or_before_due=on_time,
        after_due=late,
        explanation=(
            f"{len(payments)} verified loan repayment(s): {on_time} paid on or before the due date"
            + (f", {late} after it." if late else ".")
            + " This is descriptive only; no penalty score is applied."
        ),
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def assess(profile: ProfileInput, evidence: list[EvidenceInput], as_of: date) -> AssessmentResult:
    w_start = as_of - timedelta(days=cfg.WINDOW_DAYS)
    in_window = [
        e for e in evidence if e.status != "WITHDRAWN" and _overlaps(e.period_start, e.period_end, w_start, as_of)
    ]
    verified = [e for e in in_window if e.status == "VERIFIED"]
    seasonal_from, seasonal_source = _seasonal_threshold(as_of, verified)

    confidence, _ = _profile_confidence(profile, in_window, verified, as_of, seasonal_from, seasonal_source)
    financial = _financial_activity(profile.segment, verified, as_of, w_start)
    repayment = _repayment(verified)

    explanations = [
        Explanation(topic="GENERAL", text="Profile Confidence and Financial Activity are separate and are never combined into one number."),
        Explanation(topic="PROFILE_CONFIDENCE", text=confidence.summary),
        Explanation(topic="FINANCIAL_ACTIVITY", text=financial.summary),
        Explanation(topic="FINANCIAL_ACTIVITY", text="Only verified evidence counts. Pending, rejected and withdrawn entries never change the financial figures."),
        Explanation(topic="FINANCIAL_ACTIVITY", text="Invoices show activity and are not counted as income; bank statement and GST summaries corroborate evidence and are never added to totals."),
        Explanation(topic="FINANCIAL_ACTIVITY", text=financial.regularity.explanation),
        Explanation(topic="FINANCIAL_ACTIVITY", text=financial.obligations.caveat),
        Explanation(topic="REPAYMENT", text=repayment.explanation),
    ]
    return AssessmentResult(
        as_of=as_of,
        calculation_version=cfg.CALCULATION_VERSION,
        rules_config_hash=cfg.config_hash(),
        disclaimer=cfg.DISCLAIMER,
        profile_confidence=confidence,
        financial_activity=financial,
        repayment=repayment,
        explanations=explanations,
        evidence_refs=[
            EvidenceRef(id=e.id, category=e.category, status=e.status, evidence_basis=e.evidence_basis)
            for e in sorted(in_window, key=lambda e: (e.period_start, str(e.id)))
        ],
    )


def group_progress(profile: ProfileInput, evidence: list[EvidenceInput], as_of: date) -> dict[str, dict]:
    """Per-group coverage/freshness used by the progress view (same rules as the assessment)."""
    w_start = as_of - timedelta(days=cfg.WINDOW_DAYS)
    in_window = [e for e in evidence if e.status != "WITHDRAWN" and _overlaps(e.period_start, e.period_end, w_start, as_of)]
    verified = [e for e in in_window if e.status == "VERIFIED"]
    seasonal_from, source = _seasonal_threshold(as_of, verified)
    _, info = _profile_confidence(profile, in_window, verified, as_of, seasonal_from, source)
    return info
