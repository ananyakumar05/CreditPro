from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.auth.consent import grant_consent, revoke_consent
from app.modules.auth.models import ConsentRecord, Role, RoleName, User
from app.modules.auth.seed import seed_roles
from app.modules.borrowers.models import BorrowerProfile, BorrowerSegment
from tests.conftest import validate_test_database_url

SAMPLE_TEST_HASH = hash_password("SyntheticTest#2026")


def test_safety_guard_rejects_dev_and_unrelated_databases() -> None:
    for forbidden in ("creditpro_dev", "postgres", "truststack", "template1"):
        with pytest.raises(RuntimeError, match="Refusing to run tests"):
            validate_test_database_url(
                f"postgresql+psycopg://user@localhost:5432/{forbidden}"
            )

    with pytest.raises(RuntimeError, match="TEST_DATABASE_URL"):
        validate_test_database_url("")


def test_tests_run_against_creditpro_test(db_session: Session) -> None:
    current_db = db_session.execute(text("SELECT current_database()")).scalar_one()
    assert current_db == "creditpro_test"


def test_seed_roles_is_idempotent(db_session: Session) -> None:
    first_run = seed_roles(db_session)
    second_run = seed_roles(db_session)

    all_roles = list(db_session.scalars(select(Role).order_by(Role.name)))
    assert [r.name for r in all_roles] == [RoleName.ADMIN.value, RoleName.BORROWER.value]
    assert [r.id for r in first_run] == [r.id for r in second_run]


def test_user_email_normalization_and_case_insensitive_uniqueness(
    db_session: Session,
) -> None:
    roles = {r.name: r for r in seed_roles(db_session)}
    borrower_role = roles[RoleName.BORROWER.value]

    user = User(
        email="  Farmer.Test@Example.COM ",
        full_name="Test Farmer One",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.email == "farmer.test@example.com"
    assert user.is_active is True

    # ORM-level duplicate with different casing
    duplicate_orm = User(
        email="FARMER.TEST@example.com",
        full_name="Duplicate Farmer",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    db_session.add(duplicate_orm)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Raw SQL insert bypassing ORM @validates must still be blocked by DB constraints
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role_id) "
                "VALUES (:id, :email, :full_name, :password_hash, :role_id)"
            ),
            {
                "id": uuid.uuid4(),
                "email": "FARMER.TEST@example.com",
                "full_name": "Raw SQL Duplicate",
                "password_hash": SAMPLE_TEST_HASH,
                "role_id": borrower_role.id,
            },
        )
    db_session.rollback()


def test_user_crud_and_role_delete_restriction(db_session: Session) -> None:
    roles = {r.name: r for r in seed_roles(db_session)}
    borrower_role = roles[RoleName.BORROWER.value]

    # Create
    user = User(
        email="crud.user@example.com",
        full_name="Initial Name",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    db_session.add(user)
    db_session.commit()

    # Read
    fetched = db_session.get(User, user.id)
    assert fetched is not None
    assert fetched.role.name == RoleName.BORROWER.value

    # Update
    fetched.full_name = "Updated Name"
    fetched.is_active = False
    db_session.commit()
    db_session.refresh(fetched)
    assert fetched.full_name == "Updated Name"
    assert fetched.is_active is False

    # Role cannot be deleted while referenced by a user (ON DELETE RESTRICT)
    db_session.delete(borrower_role)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Delete user
    user_to_delete = db_session.get(User, user.id)
    assert user_to_delete is not None
    db_session.delete(user_to_delete)
    db_session.commit()
    assert db_session.get(User, user.id) is None


def test_consent_history_preserved_across_revoke_and_regrant(
    db_session: Session,
) -> None:
    roles = {r.name: r for r in seed_roles(db_session)}
    user = User(
        email="consent.user@example.com",
        full_name="Consent Test User",
        password_hash=SAMPLE_TEST_HASH,
        role_id=roles[RoleName.BORROWER.value].id,
    )
    db_session.add(user)
    db_session.commit()

    t0 = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
    first_grant = grant_consent(
        db_session,
        user_id=user.id,
        consent_type="DATA_PROCESSING",
        policy_version="v1.0",
        purpose="Collect and verify borrower evidence.",
        granted_at=t0,
    )
    assert first_grant.is_active is True

    # Simultaneous duplicate active grant of same type is rejected
    with pytest.raises(IntegrityError):
        grant_consent(
            db_session,
            user_id=user.id,
            consent_type="DATA_PROCESSING",
            policy_version="v1.0",
            purpose="Duplicate active grant.",
            granted_at=t0 + timedelta(minutes=1),
        )
    db_session.rollback()

    # Revoking before granted_at violates DB check constraint
    first_grant = db_session.get(ConsentRecord, first_grant.id)
    assert first_grant is not None
    with pytest.raises(IntegrityError):
        revoke_consent(
            db_session,
            consent_record_id=first_grant.id,
            revoked_at=t0 - timedelta(minutes=5),
        )
    db_session.rollback()

    # Valid revocation updates existing record in place
    t1 = t0 + timedelta(days=1)
    revoked = revoke_consent(
        db_session,
        consent_record_id=first_grant.id,
        revoked_at=t1,
    )
    assert revoked.id == first_grant.id
    assert revoked.granted is False
    assert revoked.revoked_at == t1
    assert revoked.is_active is False

    # Re-granting creates a brand new record while preserving historical row
    t2 = t1 + timedelta(days=1)
    second_grant = grant_consent(
        db_session,
        user_id=user.id,
        consent_type="DATA_PROCESSING",
        policy_version="v1.1",
        purpose="Re-consented under updated policy.",
        granted_at=t2,
    )
    assert second_grant.id != first_grant.id
    assert second_grant.is_active is True

    history = list(
        db_session.scalars(
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user.id)
            .order_by(ConsentRecord.granted_at)
        )
    )
    assert len(history) == 2
    assert history[0].id == first_grant.id
    assert history[0].revoked_at == t1
    assert history[1].id == second_grant.id
    assert history[1].revoked_at is None


def test_borrower_profile_segments_extensible_details_and_constraints(
    db_session: Session,
) -> None:
    roles = {r.name: r for r in seed_roles(db_session)}
    borrower_role = roles[RoleName.BORROWER.value]

    farmer_user = User(
        email="farmer.sample@example.com",
        full_name="Sample Farmer",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    startup_user = User(
        email="startup.sample@example.com",
        full_name="Sample Founder",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    db_session.add_all([farmer_user, startup_user])
    db_session.commit()

    farmer_profile = BorrowerProfile(
        user_id=farmer_user.id,
        segment=BorrowerSegment.FARMER.value,
        entity_name="Sample Green Farms",
        state="Karnataka",
        district="Mysuru",
        primary_activity="Seasonal millet and pulses cultivation",
        years_active=5,
        segment_details={
            "crops": ["ragi", "pulses"],
            "seasons": ["kharif", "rabi"],
            "irrigation_type": "rainfed",
        },
    )
    startup_profile = BorrowerProfile(
        user_id=startup_user.id,
        segment=BorrowerSegment.STARTUP.value,
        entity_name="Sample AgriTech Pvt Ltd",
        state="Maharashtra",
        district="Pune",
        primary_activity="B2B cold-chain logistics",
        years_active=2,
        segment_details={
            "entity_type": "private_limited",
            "stage": "early_revenue",
        },
    )
    db_session.add_all([farmer_profile, startup_profile])
    db_session.commit()

    db_session.refresh(farmer_profile)
    db_session.refresh(startup_profile)
    assert farmer_profile.segment == "FARMER"
    assert farmer_profile.segment_details["crops"] == ["ragi", "pulses"]
    assert startup_profile.segment == "STARTUP"
    assert startup_profile.segment_details["stage"] == "early_revenue"

    # Update profile & extensible JSONB details
    farmer_profile.years_active = 6
    farmer_profile.segment_details = {
        **farmer_profile.segment_details,
        "irrigation_type": "drip",
    }
    db_session.commit()
    db_session.refresh(farmer_profile)
    assert farmer_profile.years_active == 6
    assert farmer_profile.segment_details["irrigation_type"] == "drip"

    # Invalid segment rejected in ORM validation
    with pytest.raises(ValueError):
        BorrowerProfile(
            user_id=farmer_user.id,
            segment="GIG_WORKER",
            entity_name="Unsupported Segment",
        )

    # Invalid segment rejected by DB CHECK constraint on raw SQL
    other_user = User(
        email="other.sample@example.com",
        full_name="Other Sample",
        password_hash=SAMPLE_TEST_HASH,
        role_id=borrower_role.id,
    )
    db_session.add(other_user)
    db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO borrower_profiles (id, user_id, segment, entity_name) "
                "VALUES (:id, :user_id, :segment, :entity_name)"
            ),
            {
                "id": uuid.uuid4(),
                "user_id": other_user.id,
                "segment": "INVALID_SEGMENT",
                "entity_name": "Invalid Segment Entity",
            },
        )
    db_session.rollback()

    # Negative years_active rejected by DB CHECK constraint
    bad_years = BorrowerProfile(
        user_id=other_user.id,
        segment=BorrowerSegment.FARMER.value,
        entity_name="Negative Years Farm",
        years_active=-1,
    )
    db_session.add(bad_years)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Deleting user cascades to borrower_profile and consent_records
    farmer_profile_id = farmer_profile.id
    farmer_user_id = farmer_user.id
    grant_consent(
        db_session,
        user_id=farmer_user_id,
        consent_type="DATA_PROCESSING",
        policy_version="v1.0",
        purpose="Test cascade delete.",
    )
    db_session.delete(farmer_user)
    db_session.commit()
    assert db_session.get(BorrowerProfile, farmer_profile_id) is None
    assert (
        db_session.scalars(
            select(ConsentRecord).where(ConsentRecord.user_id == farmer_user_id)
        ).first()
        is None
    )
