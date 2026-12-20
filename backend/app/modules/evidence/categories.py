"""Evidence category registry.

Single place that defines every evidence category: which segments may use it,
how it is treated financially (``flow_role``), which confidence group it
contributes to, whether an amount is required, and a versioned Pydantic model
for its category-specific ``details``.

Adding a category or a new borrower segment means editing this file only; the
database stores the category code as plain text (no enum), and the API serves
field specifications generated from these models so the frontend can render
forms without hardcoding them.

Freshness rules for the assessment live separately in the assessment module.
"""

from __future__ import annotations

import types
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal, Union, get_args, get_origin

from annotated_types import Ge, Gt, Le, MaxLen, MinLen
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.borrowers.models import BorrowerSegment


class FlowRole(StrEnum):
    """How an evidence category is treated in financial calculations."""

    CASH_INFLOW = "CASH_INFLOW"  # counted as income
    CASH_OUTFLOW = "CASH_OUTFLOW"  # counted as spending
    OBLIGATION = "OBLIGATION"  # recurring bill/insurance; observed, not proof of affordability
    REPAYMENT = "REPAYMENT"  # loan repayment history
    ACTIVITY = "ACTIVITY"  # shows activity (e.g. invoices, crop cycles); never summed as cash
    SUMMARY = "SUMMARY"  # corroboration (bank/GST summaries); never added to totals


FLOW_ROLE_EXPLANATIONS: dict[FlowRole, str] = {
    FlowRole.CASH_INFLOW: "Counted as income once verified.",
    FlowRole.CASH_OUTFLOW: "Counted as spending once verified.",
    FlowRole.OBLIGATION: (
        "Shows recurring obligations being met. Payment consistency alone does not "
        "prove affordability."
    ),
    FlowRole.REPAYMENT: "Builds repayment history. Having no repayment history is not negative.",
    FlowRole.ACTIVITY: (
        "Shows business or farming activity. It is not counted as income, to avoid "
        "double counting with actual payments received."
    ),
    FlowRole.SUMMARY: (
        "Corroborates other evidence and raises confidence. It is never added to "
        "income or spending totals."
    ),
}


class ConfidenceGroup(StrEnum):
    INCOME = "INCOME"
    COSTS = "COSTS"
    ACTIVITY = "ACTIVITY"
    RECURRING = "RECURRING"
    CORROBORATION = "CORROBORATION"


# ---------------------------------------------------------------------------
# Shared option sets
# ---------------------------------------------------------------------------

Season = Literal["KHARIF", "RABI", "ZAID", "PERENNIAL"]
Frequency = Literal["MONTHLY", "QUARTERLY", "HALF_YEARLY", "ANNUAL", "ONE_TIME"]
CustomerType = Literal["B2B", "B2C", "GOVERNMENT"]

# Display labels for option codes where simple title-casing is not good enough.
OPTION_LABELS: dict[str, str] = {
    "KHARIF": "Kharif (approx. Jun–Oct)",
    "RABI": "Rabi (approx. Nov–Mar)",
    "ZAID": "Zaid (approx. Mar–Jun)",
    "B2B": "Businesses (B2B)",
    "B2C": "Consumers (B2C)",
    "GSTR_1": "GSTR-1",
    "GSTR_3B": "GSTR-3B",
    "GSTR_4": "GSTR-4",
    "GSTR_9": "GSTR-9",
    "UPI": "UPI",
    "NBFC": "NBFC",
    "MFI": "Microfinance institution (MFI)",
    "SHG": "Self-help group (SHG)",
    "FPO_COOPERATIVE": "FPO / cooperative",
    "MANDI_APMC": "Mandi / APMC",
    "GOVT_SCHEME": "Government scheme",
    "MARGINAL_LT_1_HA": "Marginal (< 1 ha)",
    "SMALL_1_2_HA": "Small (1–2 ha)",
    "MEDIUM_2_10_HA": "Medium (2–10 ha)",
    "LARGE_GT_10_HA": "Large (> 10 ha)",
    "SIZE_1_2": "1–2 people",
    "SIZE_3_10": "3–10 people",
    "SIZE_11_50": "11–50 people",
    "SIZE_50_PLUS": "More than 50 people",
}


def option_label(code: str) -> str:
    return OPTION_LABELS.get(code, code.replace("_", " ").capitalize())


class _Details(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _non_blank(value: str | None) -> str | None:
    if value is not None and not value.strip():
        raise ValueError("must not be blank")
    return value


# ---------------------------------------------------------------------------
# Farmer categories
# ---------------------------------------------------------------------------


class CropCycleDetails(_Details):
    crop: str = Field(title="Crop", min_length=2, max_length=80)
    season: Season = Field(title="Season")
    area_band: Literal["MARGINAL_LT_1_HA", "SMALL_1_2_HA", "MEDIUM_2_10_HA", "LARGE_GT_10_HA"] = (
        Field(title="Area cultivated")
    )
    outcome: Literal["IN_PROGRESS", "HARVESTED", "PARTIAL_LOSS", "CROP_FAILURE"] = Field(
        title="Outcome"
    )


class InputPurchaseDetails(_Details):
    input_type: Literal["SEED", "FERTILISER", "PESTICIDE", "ANIMAL_FEED", "IRRIGATION", "OTHER"] = (
        Field(title="Input type")
    )
    season: Season | None = Field(default=None, title="Season (if known)")


class EquipmentExpenseDetails(_Details):
    expense_type: Literal["PURCHASE", "MAINTENANCE", "RENTAL"] = Field(title="Expense type")
    item: str = Field(title="Equipment or item", min_length=2, max_length=80)


class FarmOperatingExpenseDetails(_Details):
    expense_type: Literal["LABOUR", "TRANSPORT", "STORAGE", "MARKET_FEES", "OTHER"] = Field(
        title="Expense type"
    )
    season: Season | None = Field(default=None, title="Season (if known)")


class ProduceSaleDetails(_Details):
    crop: str = Field(title="Crop or produce", min_length=2, max_length=80)
    quantity: Decimal = Field(title="Quantity sold", gt=0, max_digits=12, decimal_places=2)
    unit: Literal["KG", "QUINTAL", "TONNE", "LITRE", "UNIT"] = Field(title="Unit")
    buyer_channel: Literal[
        "MANDI_APMC", "FPO_COOPERATIVE", "DIRECT_BUYER", "CONTRACT_FARMING", "OTHER"
    ] = Field(title="Sold through")
    season: Season | None = Field(default=None, title="Season (if known)")


class OtherFarmIncomeDetails(_Details):
    source: Literal["DAIRY", "POULTRY", "FISHERIES", "GOVT_SCHEME", "WAGE_LABOUR", "OTHER"] = Field(
        title="Income source"
    )


# ---------------------------------------------------------------------------
# Startup categories
# ---------------------------------------------------------------------------


class SalesInvoiceDetails(_Details):
    invoice_count: int = Field(title="Number of invoices", ge=1, le=10000)
    customer_type: CustomerType = Field(title="Customer type")
    invoice_reference: str | None = Field(
        default=None, title="Invoice number or range (optional)", max_length=60
    )

    _check_ref = field_validator("invoice_reference")(_non_blank)


class CustomerPaymentDetails(_Details):
    payment_mode: Literal["BANK_TRANSFER", "UPI", "CHEQUE", "CASH", "CARD", "OTHER"] = Field(
        title="Payment mode"
    )
    customer_type: CustomerType = Field(title="Customer type")
    invoice_evidence_id: uuid.UUID | None = Field(
        default=None,
        title="Linked invoice entry (optional)",
        json_schema_extra={"ref_category": "SALES_INVOICE"},
    )


class OtherBusinessIncomeDetails(_Details):
    source: Literal["GRANT", "INTEREST", "ASSET_SALE", "OTHER"] = Field(title="Income source")


class OperatingExpenseDetails(_Details):
    expense_type: Literal[
        "RENT", "INVENTORY", "MARKETING", "SOFTWARE", "LOGISTICS", "PROFESSIONAL_FEES", "OTHER"
    ] = Field(title="Expense type")


class PayrollSummaryDetails(_Details):
    headcount_band: Literal["SIZE_1_2", "SIZE_3_10", "SIZE_11_50", "SIZE_50_PLUS"] = Field(
        title="People paid"
    )


class RecurringBillDetails(_Details):
    bill_type: Literal["RENT", "INTERNET", "SOFTWARE_SUBSCRIPTION", "MAINTENANCE", "OTHER"] = Field(
        title="Bill type"
    )
    frequency: Frequency = Field(title="Billing frequency")


class GstFilingSummaryDetails(_Details):
    return_type: Literal["GSTR_1", "GSTR_3B", "GSTR_4", "GSTR_9", "OTHER"] = Field(
        title="Return type"
    )
    declared_turnover: Decimal | None = Field(
        default=None,
        title="Declared turnover in ₹ (optional)",
        ge=0,
        max_digits=14,
        decimal_places=2,
    )


# ---------------------------------------------------------------------------
# Categories available to both segments
# ---------------------------------------------------------------------------


class UtilityBillDetails(_Details):
    utility_type: Literal["ELECTRICITY", "WATER", "MOBILE", "INTERNET", "GAS", "OTHER"] = Field(
        title="Utility"
    )
    frequency: Frequency = Field(default="MONTHLY", title="Billing frequency")


class InsurancePaymentDetails(_Details):
    insurance_type: Literal["CROP", "LIVESTOCK", "HEALTH", "ASSET", "BUSINESS", "LIFE", "OTHER"] = (
        Field(title="Insurance type")
    )
    frequency: Frequency = Field(title="Premium frequency")


class OtherRecurringExpenseDetails(_Details):
    expense_description: str = Field(title="What is this expense?", min_length=3, max_length=120)
    frequency: Frequency = Field(title="Frequency")


class LoanRepaymentDetails(_Details):
    lender_type: Literal[
        "BANK", "NBFC", "MFI", "COOPERATIVE", "SHG", "GOVT_SCHEME", "INFORMAL", "OTHER"
    ] = Field(title="Lender type")
    due_date: date = Field(title="Instalment due date")
    paid_date: date | None = Field(default=None, title="Date paid (if paid)")
    amount_due: Decimal | None = Field(
        default=None, title="Amount due in ₹ (optional)", ge=0, max_digits=14, decimal_places=2
    )


class BankStatementSummaryDetails(_Details):
    total_credits: Decimal = Field(
        title="Total credits in ₹", ge=0, max_digits=14, decimal_places=2
    )
    total_debits: Decimal = Field(title="Total debits in ₹", ge=0, max_digits=14, decimal_places=2)
    months_covered: int = Field(title="Months covered", ge=1, le=12)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

FARMER = frozenset({BorrowerSegment.FARMER})
STARTUP = frozenset({BorrowerSegment.STARTUP})
BOTH = frozenset({BorrowerSegment.FARMER, BorrowerSegment.STARTUP})


@dataclass(frozen=True)
class CategoryDefinition:
    code: str
    label: str
    description: str
    segments: frozenset[BorrowerSegment]
    flow_role: FlowRole
    group: ConfidenceGroup
    amount_required: bool
    amount_label: str
    period_hint: str
    details_model: type[BaseModel]
    details_version: int = 1
    allows_future_period_end: bool = False


_DEFINITIONS: tuple[CategoryDefinition, ...] = (
    # Farmer
    CategoryDefinition(
        "CROP_CYCLE", "Crop cycle", "A crop you sowed, with its season and outcome.",
        FARMER, FlowRole.ACTIVITY, ConfidenceGroup.ACTIVITY, False,
        "Expected or actual harvest value in ₹ (optional)",
        "Sowing date to harvest date (expected harvest if still growing).",
        CropCycleDetails, allows_future_period_end=True,
    ),
    CategoryDefinition(
        "INPUT_PURCHASE", "Input purchase", "Seeds, fertiliser, pesticide, feed or irrigation inputs.",
        FARMER, FlowRole.CASH_OUTFLOW, ConfidenceGroup.COSTS, True,
        "Amount paid in ₹", "Date(s) of purchase.", InputPurchaseDetails,
    ),
    CategoryDefinition(
        "EQUIPMENT_EXPENSE", "Equipment purchase or maintenance",
        "Buying, repairing or renting farm equipment.",
        FARMER, FlowRole.CASH_OUTFLOW, ConfidenceGroup.COSTS, True,
        "Amount paid in ₹", "Date(s) of the expense.", EquipmentExpenseDetails,
    ),
    CategoryDefinition(
        "FARM_OPERATING_EXPENSE", "Other farm operating expense",
        "Labour, transport, storage, market fees and similar costs.",
        FARMER, FlowRole.CASH_OUTFLOW, ConfidenceGroup.COSTS, True,
        "Amount paid in ₹", "Period the expense covers.", FarmOperatingExpenseDetails,
    ),
    CategoryDefinition(
        "PRODUCE_SALE", "Produce sale", "Money received from selling your harvest or produce.",
        FARMER, FlowRole.CASH_INFLOW, ConfidenceGroup.INCOME, True,
        "Amount received in ₹", "Date(s) of sale.", ProduceSaleDetails,
    ),
    CategoryDefinition(
        "OTHER_FARM_INCOME", "Other farm income",
        "Dairy, poultry, fisheries, government scheme payments or farm wage income.",
        FARMER, FlowRole.CASH_INFLOW, ConfidenceGroup.INCOME, True,
        "Amount received in ₹", "Period the income covers.", OtherFarmIncomeDetails,
    ),
    # Startup
    CategoryDefinition(
        "SALES_INVOICE", "Sales invoices",
        "Invoices you raised. Shows business activity; link payments to them when received.",
        STARTUP, FlowRole.ACTIVITY, ConfidenceGroup.ACTIVITY, True,
        "Total invoiced value in ₹", "Invoice date or range.", SalesInvoiceDetails,
    ),
    CategoryDefinition(
        "CUSTOMER_PAYMENT", "Customer payment received",
        "Money actually received from customers. Link it to an invoice entry if you can.",
        STARTUP, FlowRole.CASH_INFLOW, ConfidenceGroup.INCOME, True,
        "Amount received in ₹", "Date(s) payment was received.", CustomerPaymentDetails,
    ),
    CategoryDefinition(
        "OTHER_BUSINESS_INCOME", "Other business income",
        "Grants, interest or asset sales. Do not include loans or equity investment.",
        STARTUP, FlowRole.CASH_INFLOW, ConfidenceGroup.INCOME, True,
        "Amount received in ₹", "Date(s) received.", OtherBusinessIncomeDetails,
    ),
    CategoryDefinition(
        "OPERATING_EXPENSE", "Operating expense",
        "Rent, inventory, marketing, software, logistics or professional fees.",
        STARTUP, FlowRole.CASH_OUTFLOW, ConfidenceGroup.COSTS, True,
        "Amount paid in ₹", "Period the expense covers.", OperatingExpenseDetails,
    ),
    CategoryDefinition(
        "PAYROLL_SUMMARY", "Payroll summary", "Total salaries or wages paid for a period.",
        STARTUP, FlowRole.CASH_OUTFLOW, ConfidenceGroup.COSTS, True,
        "Total paid in ₹", "Payroll period.", PayrollSummaryDetails,
    ),
    CategoryDefinition(
        "RECURRING_BILL", "Recurring business bill",
        "Regular bills such as rent, internet or software subscriptions.",
        STARTUP, FlowRole.OBLIGATION, ConfidenceGroup.RECURRING, True,
        "Amount paid in ₹", "Billing period.", RecurringBillDetails,
    ),
    CategoryDefinition(
        "GST_FILING_SUMMARY", "GST filing summary",
        "A GST return you filed. Corroborates turnover; not counted as income.",
        STARTUP, FlowRole.SUMMARY, ConfidenceGroup.CORROBORATION, False,
        "Tax paid in ₹ (optional)", "Return period.", GstFilingSummaryDetails,
    ),
    # Both segments
    CategoryDefinition(
        "UTILITY_BILL", "Utility bill", "Electricity, water, mobile, internet or gas bill payment.",
        BOTH, FlowRole.OBLIGATION, ConfidenceGroup.RECURRING, True,
        "Amount paid in ₹", "Billing period.", UtilityBillDetails,
    ),
    CategoryDefinition(
        "INSURANCE_PAYMENT", "Insurance payment", "Crop, livestock, health, asset or business insurance premium.",
        BOTH, FlowRole.OBLIGATION, ConfidenceGroup.RECURRING, True,
        "Premium paid in ₹", "Period the premium covers.", InsurancePaymentDetails,
    ),
    CategoryDefinition(
        "OTHER_RECURRING_EXPENSE", "Other recurring expense",
        "Any other regular expense relevant to your farm or business.",
        BOTH, FlowRole.OBLIGATION, ConfidenceGroup.RECURRING, True,
        "Amount paid in ₹", "Period the expense covers.", OtherRecurringExpenseDetails,
    ),
    CategoryDefinition(
        "LOAN_REPAYMENT", "Loan repayment", "An instalment paid on an existing loan.",
        BOTH, FlowRole.REPAYMENT, ConfidenceGroup.RECURRING, True,
        "Amount paid in ₹", "Instalment period.", LoanRepaymentDetails,
    ),
    CategoryDefinition(
        "BANK_STATEMENT_SUMMARY", "Bank statement summary",
        "Totals from a bank statement. Corroborates other evidence; not added to totals.",
        BOTH, FlowRole.SUMMARY, ConfidenceGroup.CORROBORATION, False,
        "Closing balance in ₹ (optional)", "Statement period.", BankStatementSummaryDetails,
    ),
)

CATEGORIES: dict[str, CategoryDefinition] = {d.code: d for d in _DEFINITIONS}


def get_category(code: str) -> CategoryDefinition | None:
    return CATEGORIES.get(code)


def categories_for_segment(segment: str) -> list[CategoryDefinition]:
    seg = BorrowerSegment(segment)
    return [d for d in _DEFINITIONS if seg in d.segments]


# ---------------------------------------------------------------------------
# Field specifications for dynamic frontend forms
# ---------------------------------------------------------------------------


def _unwrap_optional(annotation: Any) -> Any:
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return annotation


def build_field_specs(model: type[BaseModel]) -> list[dict[str, Any]]:
    """Describe a details model as simple form-field specs for the frontend."""
    specs: list[dict[str, Any]] = []
    for name, field in model.model_fields.items():
        inner = _unwrap_optional(field.annotation)
        extra = field.json_schema_extra if isinstance(field.json_schema_extra, dict) else {}
        spec: dict[str, Any] = {
            "name": name,
            "label": field.title or name.replace("_", " ").capitalize(),
            "required": field.is_required(),
        }
        if not field.is_required() and field.default is not None:
            spec["default"] = field.default

        if get_origin(inner) is Literal:
            spec["type"] = "select"
            spec["options"] = [
                {"value": value, "label": option_label(value)} for value in get_args(inner)
            ]
        elif inner is bool:
            spec["type"] = "boolean"
        elif inner is int:
            spec["type"] = "integer"
        elif inner in (Decimal, float):
            spec["type"] = "number"
        elif inner is date:
            spec["type"] = "date"
        elif inner is uuid.UUID:
            spec["type"] = "evidence_ref"
            spec["ref_category"] = extra.get("ref_category")
        else:
            spec["type"] = "text"

        for constraint in field.metadata:
            if isinstance(constraint, (Ge, Gt)):
                spec["min"] = float(getattr(constraint, "ge", None) or getattr(constraint, "gt", 0))
            elif isinstance(constraint, Le):
                spec["max"] = float(constraint.le)
            elif isinstance(constraint, MaxLen):
                spec["max_length"] = constraint.max_length
            elif isinstance(constraint, MinLen):
                spec["min_length"] = constraint.min_length
        specs.append(spec)
    return specs
