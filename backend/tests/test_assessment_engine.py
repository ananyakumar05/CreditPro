"""Unit tests for the pure rule-based engine (no database)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.assessment import engine
from app.modules.assessment import rules_config as cfg
from app.modules.assessment.schemas import EvidenceInput, ProfileInput
from app.modules.evidence.categories import get_category

AS_OF = date(2026, 12, 20)


def profile(segment: str = "FARMER", **overrides: object) -> ProfileInput:
    data = {
        "segment": segment,
        "entity_name": "Synthetic Entity",
        "state": "Karnataka",
        "district": "Mandya",
        "primary_activity": "Paddy",
        "years_active": 4,
        "segment_details": {"landholding_band": "small_1_2_ha"},
    }
    data.update(overrides)
    return ProfileInput(**data)


def ev(
    category: str,
    start: date,
    end: date | None = None,
    amount: str | None = "1000",
    *,
    status: str = "VERIFIED",
    basis: str = "DOCUMENT_SUPPORTED",
    **details: object,
) -> EvidenceInput:
    definition = get_category(category)
    assert definition is not None
    return EvidenceInput(
        id=uuid.uuid4(),
        category=category,
        group=definition.group.value,
        flow_role=definition.flow_role.value,
        status=status,
        period_start=start,
        period_end=end or start,
        amount=Decimal(amount) if amount is not None else None,
        details=details,
        evidence_basis=basis,
    )


def component(result, key: str):
    return next(c for c in result.profile_confidence.components if c.key == key)


# ---------------------------------------------------------------------------


def test_first_time_borrower_is_unavailable_not_negative() -> None:
    result = engine.assess(profile(), [], AS_OF)
    assert result.repayment.status == "UNAVAILABLE"
    assert "not treated as negative" in result.repayment.explanation
    fa = result.financial_activity
    assert fa.status == "INSUFFICIENT_VERIFIED_EVIDENCE"
    assert fa.total_inflows is None and fa.net_surplus is None
    assert "not treated as negative" in fa.summary
    assert result.profile_confidence.band == "LOW"
    assert result.profile_confidence.points == 10  # only the complete profile
    assert result.disclaimer.startswith("Experimental rule-based assessment")
    assert result.rules_config_hash == cfg.config_hash()


def test_missing_groups_lower_only_confidence() -> None:
    sale = ev("PRODUCE_SALE", date(2026, 11, 10), amount="50000", season="KHARIF")
    result = engine.assess(profile(), [sale], AS_OF)
    assert result.financial_activity.status == "AVAILABLE"
    assert result.financial_activity.total_inflows == Decimal("50000.00")
    coverage = component(result, "evidence_coverage")
    assert coverage.points == 7.5
    assert "lower confidence only" in coverage.explanation


def test_pending_rejected_and_withdrawn_never_change_financial_figures() -> None:
    verified = ev("PRODUCE_SALE", date(2026, 11, 10), amount="50000")
    base = engine.assess(profile(), [verified], AS_OF).financial_activity
    noisy = [
        verified,
        ev("PRODUCE_SALE", date(2026, 11, 12), amount="90000", status="PENDING"),
        ev("PRODUCE_SALE", date(2026, 11, 13), amount="70000", status="REJECTED"),
        ev("INPUT_PURCHASE", date(2026, 11, 1), amount="20000", status="PENDING", input_type="SEED"),
        ev("PRODUCE_SALE", date(2026, 11, 14), amount="10000", status="WITHDRAWN"),
    ]
    after = engine.assess(profile(), noisy, AS_OF).financial_activity
    assert after.total_inflows == base.total_inflows
    assert after.total_outflows == base.total_outflows
    assert after.net_surplus == base.net_surplus


def test_invoices_and_summaries_are_never_added_to_income() -> None:
    invoice = ev("SALES_INVOICE", date(2026, 11, 1), date(2026, 11, 30), amount="100000")
    bank = ev("BANK_STATEMENT_SUMMARY", date(2026, 9, 1), date(2026, 11, 30), amount=None,
              total_credits="300000", total_debits="250000", months_covered=3)
    gst = ev("GST_FILING_SUMMARY", date(2026, 10, 1), date(2026, 10, 31), amount=None, return_type="GSTR_3B")
    only_activity = engine.assess(profile("STARTUP"), [invoice, bank, gst], AS_OF).financial_activity
    assert only_activity.status == "INSUFFICIENT_VERIFIED_EVIDENCE"
    assert only_activity.total_inflows is None

    payment = ev("CUSTOMER_PAYMENT", date(2026, 12, 10), amount="40000")
    with_payment = engine.assess(profile("STARTUP"), [invoice, bank, gst, payment], AS_OF).financial_activity
    assert with_payment.total_inflows == Decimal("40000.00")


def test_farmer_harvest_income_is_regular_when_it_follows_crop_cycles() -> None:
    evidence = [
        ev("CROP_CYCLE", date(2026, 6, 15), date(2026, 10, 20), amount=None, crop="Paddy",
           season="KHARIF", area_band="SMALL_1_2_HA", outcome="HARVESTED"),
        ev("PRODUCE_SALE", date(2026, 11, 5), amount="60000", season="KHARIF"),
        ev("CROP_CYCLE", date(2025, 11, 10), date(2026, 3, 20), amount=None, crop="Ragi",
           season="RABI", area_band="SMALL_1_2_HA", outcome="HARVESTED"),
        ev("PRODUCE_SALE", date(2026, 4, 2), amount="30000", season="RABI"),
    ]
    regularity = engine.assess(profile(), evidence, AS_OF).financial_activity.regularity
    assert regularity.basis == "SEASONAL"
    assert regularity.label == "REGULAR"
    assert "not penalised" in regularity.explanation

    # The same two lump-sum receipts judged monthly (startup rules) are not regular.
    startup = [
        ev("CUSTOMER_PAYMENT", date(2026, 4, 2), amount="30000"),
        ev("CUSTOMER_PAYMENT", date(2026, 11, 5), amount="60000"),
    ]
    assert engine.assess(profile("STARTUP"), startup, AS_OF).financial_activity.regularity.label == "IRREGULAR"


def test_crop_failure_is_not_counted_against_regularity() -> None:
    evidence = [
        ev("CROP_CYCLE", date(2026, 6, 15), date(2026, 10, 20), amount=None, crop="Paddy",
           season="KHARIF", area_band="SMALL_1_2_HA", outcome="CROP_FAILURE"),
    ]
    regularity = engine.assess(profile(), evidence, AS_OF).financial_activity.regularity
    assert regularity.label == "INSUFFICIENT_DATA"
    assert regularity.metrics["crop_failures"] == 1


@pytest.mark.parametrize(
    ("months_with_income", "months_span", "expected"),
    [(6, 6, "REGULAR"), (3, 6, "VARIABLE"), (1, 6, "IRREGULAR"), (2, 2, "INSUFFICIENT_DATA")],
)
def test_startup_monthly_regularity_labels(months_with_income: int, months_span: int, expected: str) -> None:
    # First payment starts the observed period; payments are spread across the span.
    start_month = 12 - months_span + 1
    months = list(range(start_month, 13))
    paid_months = [months[0]] + months[1:][: months_with_income - 1]
    evidence = [ev("CUSTOMER_PAYMENT", date(2026, m, 5), amount="20000") for m in paid_months]
    assert engine.assess(profile("STARTUP"), evidence, AS_OF).financial_activity.regularity.label == expected


def test_self_declared_verified_entries_count_half_for_document_support() -> None:
    evidence = [
        ev("PRODUCE_SALE", date(2026, 11, 10), basis="DOCUMENT_SUPPORTED"),
        ev("PRODUCE_SALE", date(2026, 11, 12), basis="SELF_DECLARED"),
    ]
    doc = component(engine.assess(profile(), evidence, AS_OF), "document_support")
    assert doc.points == pytest.approx(cfg.WEIGHTS["document_support"] * 0.75, abs=0.06)
    assert "count half" in doc.explanation


@pytest.mark.parametrize(("points", "band"), [(0, "LOW"), (39, "LOW"), (40, "MEDIUM"), (69, "MEDIUM"), (70, "HIGH"), (100, "HIGH")])
def test_band_thresholds(points: int, band: str) -> None:
    assert engine._band(points) == band


def test_repayment_is_descriptive_when_observed() -> None:
    evidence = [
        ev("LOAN_REPAYMENT", date(2026, 10, 5), amount="5000", lender_type="BANK", due_date="2026-10-05", paid_date="2026-10-04"),
        ev("LOAN_REPAYMENT", date(2026, 11, 9), amount="5000", lender_type="BANK", due_date="2026-11-05", paid_date="2026-11-09"),
    ]
    repayment = engine.assess(profile("STARTUP"), evidence, AS_OF).repayment
    assert repayment.status == "OBSERVED"
    assert (repayment.payments_recorded, repayment.on_or_before_due, repayment.after_due) == (2, 1, 1)
    assert "no penalty score" in repayment.explanation


def test_window_excludes_old_evidence_and_prorates_boundary_entries() -> None:
    old = ev("CUSTOMER_PAYMENT", date(2025, 6, 1), amount="99999")
    straddling = ev("OPERATING_EXPENSE", AS_OF - timedelta(days=cfg.WINDOW_DAYS + 9), AS_OF - timedelta(days=cfg.WINDOW_DAYS - 10),
                    amount="2000", expense_type="RENT")  # 20 days, 11 inside the window
    payment = ev("CUSTOMER_PAYMENT", date(2026, 12, 1), amount="10000")
    fa = engine.assess(profile("STARTUP"), [old, straddling, payment], AS_OF).financial_activity
    assert fa.total_inflows == Decimal("10000.00")
    assert fa.operating_outflows == Decimal("1100.00")
    assert len(fa.monthly) == 13  # every month touched by the 365-day window


def test_obligations_are_outflows_with_affordability_caveat() -> None:
    evidence = [
        ev("CUSTOMER_PAYMENT", date(2026, 11, 10), amount="50000"),
        ev("UTILITY_BILL", date(2026, 10, 1), date(2026, 10, 31), amount="1500", utility_type="ELECTRICITY"),
        ev("UTILITY_BILL", date(2026, 11, 1), date(2026, 11, 30), amount="1500", utility_type="ELECTRICITY"),
        ev("OPERATING_EXPENSE", date(2026, 11, 1), amount="10000", expense_type="RENT"),
    ]
    fa = engine.assess(profile("STARTUP"), evidence, AS_OF).financial_activity
    assert fa.obligations.months_observed == 2 and fa.obligations.entries == 2
    assert fa.obligations_paid == Decimal("3000.00")
    assert fa.total_outflows == Decimal("13000.00")
    assert fa.net_surplus == Decimal("37000.00")
    assert "does not by itself prove affordability" in fa.obligations.caveat


def test_farmer_crop_cycles_take_precedence_over_calendar_seasons() -> None:
    # Farmer's own cycles: latest started 2026-08-01, previous 2026-01-10 -> seasonal threshold 2026-01-10.
    cycles = [
        ev("CROP_CYCLE", date(2026, 1, 10), date(2026, 5, 1), amount=None, crop="Ragi", season="RABI",
           area_band="SMALL_1_2_HA", outcome="HARVESTED"),
        ev("CROP_CYCLE", date(2026, 8, 1), date(2026, 12, 1), amount=None, crop="Paddy", season="KHARIF",
           area_band="SMALL_1_2_HA", outcome="HARVESTED"),
    ]
    threshold, source = engine._seasonal_threshold(AS_OF, cycles)
    assert threshold == date(2026, 1, 10) and source == "your verified crop cycles"

    # Without crop cycles, calendar seasons apply: current = Rabi 2026-27 (from Nov), previous = Kharif 2026 (from Jun).
    threshold, source = engine._seasonal_threshold(AS_OF, [])
    assert threshold == date(2026, 6, 1) and "default calendar seasons" in source

    sale_in_rabi = ev("INPUT_PURCHASE", date(2026, 2, 1), amount="4000", input_type="SEED")
    result = engine.assess(profile(), cycles + [sale_in_rabi], AS_OF)
    assert "your verified crop cycles" in component(result, "freshness").explanation


def test_profile_confidence_and_financial_activity_stay_separate() -> None:
    result = engine.assess(profile(), [ev("PRODUCE_SALE", date(2026, 11, 10))], AS_OF)
    dumped = result.model_dump()
    assert "points" not in dumped["financial_activity"]
    assert "band" not in dumped["financial_activity"]
    assert {"band", "points", "components"} <= set(dumped["profile_confidence"])
    assert sum(c.max_points for c in result.profile_confidence.components) == 100


def test_incomplete_profile_lowers_completeness_and_names_missing_fields() -> None:
    result = engine.assess(profile(district=None, years_active=None), [], AS_OF)
    comp = component(result, "profile_completeness")
    assert comp.points == pytest.approx(10 * 4 / 6, abs=0.06)
    assert "district" in comp.explanation and "years active" in comp.explanation


def test_freshness_is_scored_against_all_areas_not_only_covered_ones() -> None:
    one_area = engine.assess(profile("STARTUP"), [ev("CUSTOMER_PAYMENT", date(2026, 12, 1))], AS_OF)
    fresh = component(one_area, "freshness")
    assert fresh.points == pytest.approx(cfg.WEIGHTS["freshness"] / len(cfg.COVERAGE_GROUPS), abs=0.06)
    assert "1 of 4 areas" in fresh.explanation
