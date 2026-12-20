"""Versioned configuration for the rule-based assessment (rules-v1.0).

Everything a reviewer might want to tune lives here: the window, the band
thresholds, component weights, default agricultural seasons and per-category
freshness rules. A hash of this configuration is stored with every snapshot so
any result can be traced to the exact rules that produced it.

These are design assumptions for a pre-ML prototype. They are NOT statistically
validated and must not be presented as a credit score.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

CALCULATION_VERSION = "rules-v1.0"
WINDOW_DAYS = 365

DISCLAIMER = (
    "Experimental rule-based assessment (rules-v1.0). Not statistically validated and not a "
    "credit score. CreditPro is not a lender and does not approve loans."
)

# Profile Confidence bands (points are an internal breakdown, never a credit score).
BAND_MEDIUM_FROM = 40
BAND_HIGH_FROM = 70

# Component maximum points (sum = 100).
WEIGHTS = {
    "profile_completeness": 10,
    "evidence_coverage": 30,
    "verification_quality": 20,
    "document_support": 15,
    "freshness": 15,
    "continuity": 10,
}

# Groups that count towards coverage (corroborating summaries are not a coverage group).
COVERAGE_GROUPS = ("INCOME", "COSTS", "ACTIVITY", "RECURRING")
SELF_DECLARED_WEIGHT = 0.5  # verified self-declared entries count half for document support

# Default agricultural seasons (month ranges, inclusive). These are approximations that
# vary by state; a farmer's own verified crop-cycle dates take precedence when available.
DEFAULT_SEASONS = {
    "KHARIF": (6, 10),  # June–October
    "RABI": (11, 3),  # November–March (crosses the year end)
    "ZAID": (3, 6),  # March–June (overlaps Rabi end and Kharif start)
}
CONTINUITY_TARGET_SEASONS = 3
CONTINUITY_TARGET_MONTHS = 12
HARVEST_SALE_GRACE_DAYS = 120  # a farm sale within this many days after a crop cycle ends matches it
CROP_CYCLE_STALE_DAYS = 450  # older crop-cycle information falls back to calendar seasons

# Startup regularity thresholds.
MIN_MONTHS_FOR_REGULARITY = 3
REGULAR_MIN_SHARE = 0.75
REGULAR_MAX_CV = 0.5
VARIABLE_MIN_SHARE = 0.5


@dataclass(frozen=True)
class FreshnessRule:
    kind: str  # "MAX_AGE_DAYS" or "SEASONAL"
    days: int | None = None

    def describe(self) -> str:
        if self.kind == "SEASONAL":
            return "covers the current or previous agricultural season"
        return f"ends within the last {self.days} days"


_D = lambda days: FreshnessRule("MAX_AGE_DAYS", days)  # noqa: E731
SEASONAL = FreshnessRule("SEASONAL")

# Default freshness per category, with segment-specific overrides below.
FRESHNESS_DEFAULTS: dict[str, FreshnessRule] = {
    "CROP_CYCLE": SEASONAL,
    "INPUT_PURCHASE": SEASONAL,
    "EQUIPMENT_EXPENSE": _D(365),
    "FARM_OPERATING_EXPENSE": SEASONAL,
    "PRODUCE_SALE": SEASONAL,
    "OTHER_FARM_INCOME": _D(180),
    "SALES_INVOICE": _D(90),
    "CUSTOMER_PAYMENT": _D(90),
    "OTHER_BUSINESS_INCOME": _D(180),
    "OPERATING_EXPENSE": _D(90),
    "PAYROLL_SUMMARY": _D(90),
    "RECURRING_BILL": _D(90),
    "GST_FILING_SUMMARY": _D(120),
    "UTILITY_BILL": _D(90),
    "INSURANCE_PAYMENT": _D(365),
    "OTHER_RECURRING_EXPENSE": _D(90),
    "LOAN_REPAYMENT": _D(90),
    "BANK_STATEMENT_SUMMARY": _D(90),
}
FRESHNESS_SEGMENT_OVERRIDES: dict[tuple[str, str], FreshnessRule] = {
    ("FARMER", "LOAN_REPAYMENT"): SEASONAL,
    ("FARMER", "BANK_STATEMENT_SUMMARY"): _D(180),
}


def freshness_rule(segment: str, category: str) -> FreshnessRule:
    return FRESHNESS_SEGMENT_OVERRIDES.get((segment, category)) or FRESHNESS_DEFAULTS.get(
        category, _D(180)
    )


def config_snapshot() -> dict:
    return {
        "version": CALCULATION_VERSION,
        "window_days": WINDOW_DAYS,
        "bands": {"MEDIUM": BAND_MEDIUM_FROM, "HIGH": BAND_HIGH_FROM},
        "weights": WEIGHTS,
        "coverage_groups": list(COVERAGE_GROUPS),
        "self_declared_weight": SELF_DECLARED_WEIGHT,
        "freshness_denominator": "all_coverage_groups",
        "default_seasons": DEFAULT_SEASONS,
        "continuity": {"seasons": CONTINUITY_TARGET_SEASONS, "months": CONTINUITY_TARGET_MONTHS},
        "harvest_sale_grace_days": HARVEST_SALE_GRACE_DAYS,
        "crop_cycle_stale_days": CROP_CYCLE_STALE_DAYS,
        "regularity": {
            "min_months": MIN_MONTHS_FOR_REGULARITY,
            "regular_min_share": REGULAR_MIN_SHARE,
            "regular_max_cv": REGULAR_MAX_CV,
            "variable_min_share": VARIABLE_MIN_SHARE,
        },
        "freshness_defaults": {k: asdict(v) for k, v in FRESHNESS_DEFAULTS.items()},
        "freshness_overrides": {f"{s}:{c}": asdict(v) for (s, c), v in FRESHNESS_SEGMENT_OVERRIDES.items()},
    }


def config_hash() -> str:
    canonical = json.dumps(config_snapshot(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
