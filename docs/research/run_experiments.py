"""Preliminary experiments on the real rules engine (rules-v1.0), for the research article.

Run:  cd backend && .venv/bin/python ../docs/research/run_experiments.py
Writes docs/research/results.json. No database is used.

All inputs are SYNTHETIC and randomly generated from a fixed seed. There are no repayment outcomes, so
nothing here measures accuracy, prediction or creditworthiness. The experiments check rule behaviour only.
"""

from __future__ import annotations

import json
import random
import sys
import uuid
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.assessment import engine  # noqa: E402
from app.modules.assessment import rules_config as cfg  # noqa: E402
from app.modules.assessment.schemas import EvidenceInput, ProfileInput  # noqa: E402
from app.modules.evidence.categories import get_category  # noqa: E402

SEED, N = 20261222, 1000
AS_OF = date(2026, 12, 20)
rng = random.Random(SEED)

FARMER = ["CROP_CYCLE", "PRODUCE_SALE", "OTHER_FARM_INCOME", "INPUT_PURCHASE", "EQUIPMENT_EXPENSE",
          "FARM_OPERATING_EXPENSE", "INSURANCE_PAYMENT", "UTILITY_BILL", "LOAN_REPAYMENT", "BANK_STATEMENT_SUMMARY"]
STARTUP = ["CUSTOMER_PAYMENT", "SALES_INVOICE", "OTHER_BUSINESS_INCOME", "OPERATING_EXPENSE", "PAYROLL_SUMMARY",
           "RECURRING_BILL", "UTILITY_BILL", "LOAN_REPAYMENT", "GST_FILING_SUMMARY", "BANK_STATEMENT_SUMMARY"]


def ev(cat, start, end=None, amount=1000, status="VERIFIED", basis="DOCUMENT_SUPPORTED", **details):
    d = get_category(cat)
    if d.flow_role.value in ("SUMMARY",) or cat == "CROP_CYCLE":
        amount = None
    return EvidenceInput(id=uuid.UUID(int=rng.getrandbits(128)), category=cat, group=d.group.value,
                         flow_role=d.flow_role.value, status=status, period_start=start, period_end=end or start,
                         amount=Decimal(amount) if amount is not None else None, details=details, evidence_basis=basis)


def profile(segment):
    return ProfileInput(segment=segment, entity_name="Synthetic", state="Karnataka", district="Mandya",
                        primary_activity="Paddy" if segment == "FARMER" else "Software", years_active=3,
                        segment_details={"synthetic": True})


def random_entry(segment, status=None):
    cat = rng.choice(FARMER if segment == "FARMER" else STARTUP)
    start = AS_OF - timedelta(days=rng.randint(0, 360))
    end = min(AS_OF, start + timedelta(days=rng.choice([0, 0, 14, 29])))
    details = {}
    if cat == "CROP_CYCLE":
        end = min(AS_OF, start + timedelta(days=rng.randint(90, 130)))
        details = {"outcome": rng.choice(["HARVESTED", "HARVESTED", "PARTIAL_LOSS", "CROP_FAILURE"])}
    if cat == "LOAN_REPAYMENT":
        details = {"due_date": start.isoformat(), "paid_date": (start + timedelta(days=rng.randint(-3, 5))).isoformat()}
    return ev(cat, start, end, rng.randint(1, 100) * 1000,
              status or rng.choices(["VERIFIED", "PENDING", "REJECTED"], [70, 20, 10])[0],
              rng.choice(["DOCUMENT_SUPPORTED", "SELF_DECLARED"]), **details)


def fin(result):
    return result.financial_activity.model_dump(mode="json")


def ladder():
    crop = ev("CROP_CYCLE", date(2026, 6, 15), date(2026, 10, 20), outcome="HARVESTED")
    steps = [("Profile only", []), ("+ crop cycle", [crop]),
             ("+ produce sale", [ev("PRODUCE_SALE", date(2026, 11, 10), amount=50000)]),
             ("+ input purchase", [ev("INPUT_PURCHASE", date(2026, 7, 1), amount=12000)]),
             ("+ insurance premium", [ev("INSURANCE_PAYMENT", date(2026, 7, 10), amount=2000)])]
    rows, acc = [], []
    for name, add in steps:
        acc = acc + add
        docs = engine.assess(profile("FARMER"), acc, AS_OF)
        self_d = engine.assess(profile("FARMER"), [e.model_copy(update={"evidence_basis": "SELF_DECLARED"}) for e in acc], AS_OF)
        f = docs.financial_activity
        rows.append({"step": name, "document_supported": docs.profile_confidence.points,
                     "band": docs.profile_confidence.band, "self_declared": self_d.profile_confidence.points,
                     "band_self_declared": self_d.profile_confidence.band, "activity_status": f.status,
                     "net_surplus": str(f.net_surplus) if f.net_surplus is not None else None,
                     "repayment": docs.repayment.status})
    return rows


def main():
    sample = []
    for i in range(N):
        seg = "FARMER" if i % 2 == 0 else "STARTUP"
        sample.append((profile(seg), [random_entry(seg) for _ in range(rng.randint(0, 12))]))
    base = [engine.assess(p, e, AS_OF) for p, e in sample]

    checks = Counter()
    for (p, e), b in zip(sample, base):
        seg = p.segment
        checks["repeat_run_identical"] += engine.assess(p, e, AS_OF) == b
        noise = [random_entry(seg, s) for s in ("PENDING", "PENDING", "REJECTED", "WITHDRAWN")]
        checks["unverified_entries_leave_financials_unchanged"] += fin(engine.assess(p, e + noise, AS_OF)) == fin(b)
        extra = [ev("BANK_STATEMENT_SUMMARY", AS_OF - timedelta(days=60), AS_OF, total_credits="900000")]
        if seg == "STARTUP":
            extra += [ev("SALES_INVOICE", AS_OF - timedelta(days=20), amount=500000), ev("GST_FILING_SUMMARY", AS_OF - timedelta(days=40), AS_OF)]
        a = engine.assess(p, e + extra, AS_OF).financial_activity
        o = b.financial_activity
        checks["invoices_and_summaries_leave_totals_unchanged"] += (a.total_inflows, a.total_outflows, a.net_surplus) == (o.total_inflows, o.total_outflows, o.net_surplus)
        no_rep = engine.assess(p, [x for x in e if x.category != "LOAN_REPAYMENT"], AS_OF)
        checks["no_repayment_history_is_unavailable"] += no_rep.repayment.status == "UNAVAILABLE"
        no_inc = engine.assess(p, [x for x in e if x.flow_role != "CASH_INFLOW"], AS_OF).financial_activity
        checks["no_income_gives_no_surplus_figure"] += no_inc.net_surplus is None and no_inc.total_inflows is None

    # Same synthetic farm income judged by the monthly rule (used for startups) and by the crop-cycle rule.
    seasonal, monthly, cross = Counter(), Counter(), Counter()
    for _ in range(N):
        entries, start = [], AS_OF - timedelta(days=rng.randint(330, 360))
        for _ in range(rng.choice([1, 2])):
            end = start + timedelta(days=rng.randint(90, 125))
            if end > AS_OF - timedelta(days=30):
                break
            entries.append(ev("CROP_CYCLE", start, end, outcome="HARVESTED"))
            if rng.random() < 0.85:  # some harvests have no recorded sale
                for _ in range(rng.choice([1, 2])):
                    entries.append(ev("PRODUCE_SALE", min(AS_OF, end + timedelta(days=rng.randint(0, 60))), amount=rng.randint(20, 90) * 1000))
            start = end + timedelta(days=rng.randint(10, 40))
        s = engine._farmer_regularity(entries).label
        _, inflow = engine._monthly_series(entries, AS_OF - timedelta(days=cfg.WINDOW_DAYS), AS_OF)
        m = engine._startup_regularity(inflow, entries, AS_OF).label
        seasonal[s] += 1
        monthly[m] += 1
        cross[f"{s} by crop cycle / {m} by month"] += 1

    # Sensitivity: how often would the band change if the assumed thresholds or weights were different?
    ratios = [{c.key: c.points / c.max_points for c in b.profile_confidence.components} for b in base]

    def bands(weights, med=cfg.BAND_MEDIUM_FROM, high=cfg.BAND_HIGH_FROM):
        t = sum(weights.values())
        pts = [round(100 * sum(weights[k] * r[k] for k in weights) / t) for r in ratios]
        return ["HIGH" if p >= high else "MEDIUM" if p >= med else "LOW" for p in pts]

    ref = bands(cfg.WEIGHTS)
    pct = lambda other: round(100 * sum(a != b for a, b in zip(ref, other)) / N, 1)  # noqa: E731
    sens = {f"thresholds {d:+d} points": pct(bands(cfg.WEIGHTS, 40 + d, 70 + d)) for d in (-10, -5, 5, 10)}
    for k in cfg.WEIGHTS:
        for f in (0.8, 1.2):
            sens[f"{k} weight x{f}"] = pct(bands({**cfg.WEIGHTS, k: cfg.WEIGHTS[k] * f}))
    sens["equal weights"] = pct(bands({k: 1 for k in cfg.WEIGHTS}))

    out = {"seed": SEED, "n": N, "as_of": AS_OF.isoformat(), "rules": cfg.CALCULATION_VERSION,
           "config_hash": cfg.config_hash(), "data": "synthetic, randomly generated; no outcomes",
           "ladder": ladder(), "property_checks": dict(checks),
           "band_distribution": dict(Counter(b.profile_confidence.band for b in base)),
           "regularity": {"crop_cycle": dict(seasonal), "monthly": dict(monthly), "cross": dict(cross)},
           "band_change_percent": sens}
    (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
