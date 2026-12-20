"""Seed clearly labelled SYNTHETIC demo data for demonstrations and screenshots.

Usage (development only):  python -m app.db.seed_demo

Creates one administrator, one farmer and one startup (``is_synthetic = true``,
names prefixed ``[SYNTHETIC]``) with evidence in mixed states, synthetic sample
documents (watermarked "SYNTHETIC SAMPLE") and administrator decisions made through
the real service layer, so audit rows and assessment snapshots are produced exactly
as in normal use.

Passwords come from DEMO_ADMIN_PASSWORD / DEMO_FARMER_PASSWORD / DEMO_STARTUP_PASSWORD
or are generated randomly and written to the git-ignored ``backend/.demo-credentials``.
They are never printed in full or committed. This data is NOT real and must never be
used as training data.
"""

from __future__ import annotations

import os
import secrets
import struct
import uuid
import zlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.db.models  # noqa: F401
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth.consent import CONSENT_POLICIES, ConsentType, record_consent_decision
from app.modules.auth.models import RoleName, User
from app.modules.auth.seed import seed_roles
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence import documents as document_service
from app.modules.evidence import service as evidence_service
from app.modules.evidence.models import EvidenceRecord
from app.modules.evidence.schemas import EvidenceCreateRequest, EvidenceUpdateRequest
from app.modules.verification import service as verification_service
from app.modules.verification.models import ReviewDecision

BACKEND_ROOT = Path(__file__).resolve().parents[2]
CREDENTIALS_FILE = BACKEND_ROOT / ".demo-credentials"

ADMIN_EMAIL = "synthetic.admin@example.com"
FARMER_EMAIL = "synthetic.farmer@example.com"
STARTUP_EMAIL = "synthetic.startup@example.com"


# ---------------------------------------------------------------------------
# Synthetic sample files
# ---------------------------------------------------------------------------


def synthetic_pdf(title: str) -> bytes:
    text = f"SYNTHETIC SAMPLE - {title} - not a real document".replace("(", "[").replace(")", "]")
    content = f"BT /F1 16 Tf 60 740 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return out


def synthetic_png(seed: int) -> bytes:
    width, height = 48, 24
    shade = 120 + seed % 100
    raw = b"".join(b"\x00" + bytes([shade, 200, 160]) * width for _ in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------


def _password(env_name: str) -> str:
    return os.environ.get(env_name) or f"Syn!{secrets.token_urlsafe(10)}9a"


def _get_or_create_user(db: Session, email: str, full_name: str, role: RoleName, password: str) -> tuple[User, bool]:
    roles = {r.name: r for r in seed_roles(db)}
    existing = db.scalars(select(User).where(User.email == email)).first()
    if existing is not None:
        return existing, False
    user = User(
        id=uuid.uuid4(),
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role_id=roles[role.value].id,
        is_active=True,
        is_synthetic=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, True


def _grant_core_consent(db: Session, user: User) -> None:
    policy = CONSENT_POLICIES[ConsentType.CORE_PLATFORM_PROCESSING]
    record_consent_decision(
        db,
        user_id=user.id,
        consent_type=ConsentType.CORE_PLATFORM_PROCESSING,
        policy_version=str(policy["policy_version"]),
        granted=True,
        actor_role=RoleName.BORROWER.value,
    )


def _profile(db: Session, user: User, **fields: object) -> BorrowerProfile:
    existing = db.scalars(select(BorrowerProfile).where(BorrowerProfile.user_id == user.id)).first()
    if existing:
        return existing
    profile = BorrowerProfile(id=uuid.uuid4(), user_id=user.id, **fields)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


# ---------------------------------------------------------------------------
# Evidence helpers (go through the real service layer)
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    db: Session
    profile: BorrowerProfile
    user: User
    admin: User
    today: date

    def d(self, days_ago: int) -> date:
        return self.today - timedelta(days=days_ago)


def _add(ctx: Ctx, category: str, title: str, start: date, end: date, amount: str | None, details: dict,
         *, docs: list[tuple[str, bytes]] | None = None) -> EvidenceRecord:
    record = evidence_service.create_evidence(
        ctx.db,
        ctx.profile,
        ctx.user,
        EvidenceCreateRequest(
            category=category,
            title=f"[SYNTHETIC] {title}",
            description="Synthetic demonstration entry. Not real financial data.",
            period_start=start,
            period_end=end,
            amount=Decimal(amount) if amount else None,
            details=details,
        ),
    )
    for name, content in docs or []:
        document_service.upload_document(
            ctx.db, profile=ctx.profile, user=ctx.user, record=record, filename=name, content=content
        )
    return record


def _verify(ctx: Ctx, record: EvidenceRecord, note: str | None = None) -> None:
    verification_service.decide(
        ctx.db, admin=ctx.admin, evidence_id=record.id, decision=ReviewDecision.VERIFIED, reason_code=None, note=note
    )


def _reject(ctx: Ctx, record: EvidenceRecord, reason: str, note: str) -> None:
    verification_service.decide(
        ctx.db, admin=ctx.admin, evidence_id=record.id, decision=ReviewDecision.REJECTED, reason_code=reason, note=note
    )


def _seed_farmer(ctx: Ctx) -> None:
    t = ctx.today
    kharif_start = date(t.year, 6, 15) if t.month >= 11 else date(t.year - 1, 6, 15)
    kharif_end = date(kharif_start.year, 10, 25)
    rabi_start = date(kharif_start.year - 1, 11, 10)
    rabi_end = date(kharif_start.year, 3, 20)

    rabi = _add(ctx, "CROP_CYCLE", "Rabi ragi crop", rabi_start, rabi_end, None,
                {"crop": "Ragi", "season": "RABI", "area_band": "SMALL_1_2_HA", "outcome": "HARVESTED"})
    rabi_sale = _add(ctx, "PRODUCE_SALE", "Ragi sale to FPO", rabi_end + timedelta(days=12), rabi_end + timedelta(days=12), "31500",
                     {"crop": "Ragi", "quantity": "9", "unit": "QUINTAL", "buyer_channel": "FPO_COOPERATIVE", "season": "RABI"},
                     docs=[("ragi-sale-slip.pdf", synthetic_pdf("Ragi FPO sale slip"))])
    kharif = _add(ctx, "CROP_CYCLE", "Kharif paddy crop", kharif_start, kharif_end, None,
                  {"crop": "Paddy", "season": "KHARIF", "area_band": "SMALL_1_2_HA", "outcome": "HARVESTED"})
    seeds = _add(ctx, "INPUT_PURCHASE", "Paddy seed and fertiliser", kharif_start, kharif_start + timedelta(days=10), "8600",
                 {"input_type": "SEED", "season": "KHARIF"},
                 docs=[("input-bill.pdf", synthetic_pdf("Seed and fertiliser bill"))])
    sale = _add(ctx, "PRODUCE_SALE", "Paddy sale at mandi", kharif_end + timedelta(days=10), kharif_end + timedelta(days=12), "64200",
                {"crop": "Paddy", "quantity": "28", "unit": "QUINTAL", "buyer_channel": "MANDI_APMC", "season": "KHARIF"},
                docs=[("mandi-receipt.pdf", synthetic_pdf("Mandi sale receipt")), ("weighbridge.png", synthetic_png(1))])
    labour = _add(ctx, "FARM_OPERATING_EXPENSE", "Harvest labour", kharif_end - timedelta(days=5), kharif_end, "6000",
                  {"expense_type": "LABOUR", "season": "KHARIF"})
    insurance = _add(ctx, "INSURANCE_PAYMENT", "Crop insurance premium", kharif_start, kharif_start, "1850",
                     {"insurance_type": "CROP", "frequency": "ANNUAL"},
                     docs=[("insurance-receipt.pdf", synthetic_pdf("Crop insurance premium receipt"))])
    bill_1 = _add(ctx, "UTILITY_BILL", "Pump electricity bill", ctx.d(75), ctx.d(46), "940",
                  {"utility_type": "ELECTRICITY", "frequency": "MONTHLY"})
    bill_2 = _add(ctx, "UTILITY_BILL", "Pump electricity bill", ctx.d(45), ctx.d(16), "1020",
                  {"utility_type": "ELECTRICITY", "frequency": "MONTHLY"},
                  docs=[("electricity-bill.png", synthetic_png(2))])
    repayment = _add(ctx, "LOAN_REPAYMENT", "Crop loan instalment", kharif_end + timedelta(days=20), kharif_end + timedelta(days=20), "12000",
                     {"lender_type": "COOPERATIVE", "due_date": (kharif_end + timedelta(days=25)).isoformat(),
                      "paid_date": (kharif_end + timedelta(days=20)).isoformat()},
                     docs=[("loan-receipt.pdf", synthetic_pdf("Cooperative loan repayment receipt"))])
    for record in (rabi, rabi_sale, kharif, seeds, sale, insurance, bill_1, bill_2, repayment):
        _verify(ctx, record, "Synthetic demo verification.")
    _reject(ctx, labour, "INSUFFICIENT_DETAIL", "Please add the number of labourers and days, or attach a payment record.")
    evidence_service.resubmit_evidence(
        ctx.db, ctx.profile, ctx.user, labour,
        EvidenceUpdateRequest(
            title="[SYNTHETIC] Harvest labour (6 workers, 5 days)",
            description="Synthetic resubmission with more detail.",
            period_start=labour.period_start,
            period_end=labour.period_end,
            amount=labour.amount,
            details=labour.details,
        ),
    )
    _add(ctx, "EQUIPMENT_EXPENSE", "Tractor rental for land preparation", ctx.d(20), ctx.d(19), "3500",
         {"expense_type": "RENTAL", "item": "Tractor"})


def _seed_startup(ctx: Ctx) -> None:
    payments = []
    for months_ago in range(6, 0, -1):
        day = ctx.d(months_ago * 30)
        invoice = _add(ctx, "SALES_INVOICE", f"Invoices month -{months_ago}", day - timedelta(days=25), day - timedelta(days=5),
                       str(90000 + months_ago * 2500),
                       {"invoice_count": 3 + months_ago % 3, "customer_type": "B2B", "invoice_reference": f"SYN-INV-{months_ago:02d}"})
        payment = _add(ctx, "CUSTOMER_PAYMENT", f"Customer payments month -{months_ago}", day, day,
                       str(82000 + (months_ago % 3) * 6000),
                       {"payment_mode": "BANK_TRANSFER", "customer_type": "B2B", "invoice_evidence_id": str(invoice.id)},
                       docs=[(f"bank-credit-{months_ago}.pdf", synthetic_pdf(f"Bank credit advice month {months_ago}"))] if months_ago % 2 == 0 else None)
        rent = _add(ctx, "OPERATING_EXPENSE", f"Warehouse rent month -{months_ago}", day - timedelta(days=29), day, "18000",
                    {"expense_type": "RENT"})
        payments.append((invoice, payment, rent))
    payroll = _add(ctx, "PAYROLL_SUMMARY", "Payroll for last quarter", ctx.d(95), ctx.d(5), "135000", {"headcount_band": "SIZE_3_10"},
                   docs=[("payroll-summary.pdf", synthetic_pdf("Payroll summary"))])
    internet = _add(ctx, "RECURRING_BILL", "Office internet", ctx.d(35), ctx.d(5), "1499",
                    {"bill_type": "INTERNET", "frequency": "MONTHLY"}, docs=[("internet-bill.png", synthetic_png(3))])
    gst = _add(ctx, "GST_FILING_SUMMARY", "GSTR-3B quarterly summary", ctx.d(120), ctx.d(30), None,
               {"return_type": "GSTR_3B", "declared_turnover": "540000"})
    bank = _add(ctx, "BANK_STATEMENT_SUMMARY", "Current account statement", ctx.d(90), ctx.d(1), None,
                {"total_credits": "510000", "total_debits": "402000", "months_covered": 3},
                docs=[("bank-statement-summary.pdf", synthetic_pdf("Bank statement summary"))])
    duplicate = _add(ctx, "CUSTOMER_PAYMENT", "Customer payment (entered twice)", payments[-1][1].period_start, payments[-1][1].period_end,
                     str(payments[-1][1].amount), {"payment_mode": "BANK_TRANSFER", "customer_type": "B2B"})

    for invoice, payment, rent in payments[:-1]:
        _verify(ctx, invoice, "Synthetic demo verification.")
        _verify(ctx, payment, "Synthetic demo verification.")
        _verify(ctx, rent, "Synthetic demo verification.")
    for record in (payroll, internet, gst, bank):
        _verify(ctx, record, "Synthetic demo verification.")
    _reject(ctx, duplicate, "DUPLICATE_SUBMISSION", "This payment is already recorded in last month's customer payments entry.")
    # The most recent month's invoice, payment and rent are left pending for the review-queue demo.


def seed_demo(db: Session, *, today: date | None = None) -> dict[str, str]:
    """Create the synthetic accounts and data. Returns {email: password} for NEW accounts only."""
    if settings.APP_ENV.lower() == "production":
        raise RuntimeError("Synthetic demo seeding is disabled in production.")
    document_service.encrypted_store.ensure_configured()
    today = today or datetime.now(timezone.utc).date()
    created: dict[str, str] = {}

    passwords = {
        ADMIN_EMAIL: _password("DEMO_ADMIN_PASSWORD"),
        FARMER_EMAIL: _password("DEMO_FARMER_PASSWORD"),
        STARTUP_EMAIL: _password("DEMO_STARTUP_PASSWORD"),
    }
    admin, new = _get_or_create_user(db, ADMIN_EMAIL, "[SYNTHETIC] Demo Administrator", RoleName.ADMIN, passwords[ADMIN_EMAIL])
    if new:
        created[ADMIN_EMAIL] = passwords[ADMIN_EMAIL]

    farmer, new = _get_or_create_user(db, FARMER_EMAIL, "[SYNTHETIC] Lakshmi Demo Farmer", RoleName.BORROWER, passwords[FARMER_EMAIL])
    if new:
        created[FARMER_EMAIL] = passwords[FARMER_EMAIL]
        _grant_core_consent(db, farmer)
    farmer_profile = _profile(
        db, farmer,
        segment="FARMER",
        entity_name="[SYNTHETIC] Lakshmi Demo Farm",
        state="Karnataka",
        district="Mandya",
        primary_activity="Paddy and ragi cultivation",
        years_active=9,
        segment_details={
            "primary_crops": ["Paddy", "Ragi"],
            "cropping_seasons": ["Kharif", "Rabi"],
            "landholding_band": "small_1_2_ha",
            "irrigation_source": "canal",
            "selling_channel": "mixed",
        },
    )

    startup, new = _get_or_create_user(db, STARTUP_EMAIL, "[SYNTHETIC] Arjun Demo Founder", RoleName.BORROWER, passwords[STARTUP_EMAIL])
    if new:
        created[STARTUP_EMAIL] = passwords[STARTUP_EMAIL]
        _grant_core_consent(db, startup)
    startup_profile = _profile(
        db, startup,
        segment="STARTUP",
        entity_name="[SYNTHETIC] Narmada ColdChain Demo Pvt Ltd",
        state="Maharashtra",
        district="Pune",
        primary_activity="Agri cold-chain logistics",
        years_active=3,
        segment_details={
            "entity_type": "private_limited",
            "registration_status": "dpiit_recognized",
            "operating_stage": "early_revenue",
            "team_size_band": "3_10",
            "revenue_model": "b2b",
        },
    )

    for user, profile, seeder in ((farmer, farmer_profile, _seed_farmer), (startup, startup_profile, _seed_startup)):
        has_evidence = db.scalar(select(EvidenceRecord.id).where(EvidenceRecord.borrower_profile_id == profile.id).limit(1))
        if has_evidence is None:
            seeder(Ctx(db=db, profile=profile, user=user, admin=admin, today=today))
    return created


def _write_credentials(created: dict[str, str]) -> None:
    lines = [f"{email} {password}\n" for email, password in created.items()]
    header = "" if CREDENTIALS_FILE.exists() else "# Synthetic local test accounts. Never commit.\n"
    with CREDENTIALS_FILE.open("a") as handle:
        handle.write(header + "".join(lines))
    CREDENTIALS_FILE.chmod(0o600)


def main() -> None:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    with SessionLocal() as db:
        created = seed_demo(db)
    if created:
        _write_credentials(created)
        print(f"Created synthetic accounts: {', '.join(created)}")
        print(f"Passwords were written to {CREDENTIALS_FILE.name} (git-ignored); they are not printed here.")
    else:
        print("Synthetic demo data already present; nothing created.")


if __name__ == "__main__":
    main()
