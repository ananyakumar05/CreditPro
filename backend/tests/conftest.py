from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session, sessionmaker

import app.db.models  # noqa: F401
from app.core.config import settings
from app.db.session import get_db
from app.main import app

if not settings.JWT_SECRET_KEY:
    settings.JWT_SECRET_KEY = "test-only-ephemeral-jwt-secret-key-minimum-32-chars"

ALLOWED_TEST_DB_NAME = "creditpro_test"
FORBIDDEN_DB_NAMES = frozenset(
    {"creditpro_dev", "postgres", "template0", "template1", "truststack"}
)
BACKEND_ROOT = Path(__file__).resolve().parent.parent


def validate_test_database_url(database_url: str) -> str:
    """Strictly ensure tests and cleanup only ever target creditpro_test."""
    if not database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be set to run database tests safely."
        )
    parsed = make_url(database_url)
    if not parsed.drivername.startswith("postgresql"):
        raise RuntimeError(
            f"Unsupported test database driver '{parsed.drivername}'; PostgreSQL required."
        )
    db_name = parsed.database
    if not db_name or db_name in FORBIDDEN_DB_NAMES or db_name != ALLOWED_TEST_DB_NAME:
        raise RuntimeError(
            f"Refusing to run tests against database '{db_name}'. "
            f"Only '{ALLOWED_TEST_DB_NAME}' is allowed."
        )
    return database_url


def assert_connected_to_test_db(session_or_conn: Session) -> None:
    """Double-check live PostgreSQL database name before any destructive test cleanup."""
    current_db = session_or_conn.execute(text("SELECT current_database()")).scalar_one()
    if current_db != ALLOWED_TEST_DB_NAME:
        raise RuntimeError(
            f"Safety abort: connected to '{current_db}', expected '{ALLOWED_TEST_DB_NAME}'."
        )


@pytest.fixture(scope="session")
def test_database_url() -> str:
    raw_url = os.environ.get("TEST_DATABASE_URL") or settings.TEST_DATABASE_URL
    return validate_test_database_url(raw_url)


@pytest.fixture(scope="session")
def test_engine(test_database_url: str) -> Generator[Engine, None, None]:
    engine = create_engine(test_database_url, pool_pre_ping=True)

    with engine.connect() as conn:
        current_db = conn.execute(text("SELECT current_database()")).scalar_one()
        if current_db != ALLOWED_TEST_DB_NAME:
            raise RuntimeError(
                f"Safety abort: connected to '{current_db}', expected '{ALLOWED_TEST_DB_NAME}'."
            )

    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(alembic_cfg, "head")

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestSessionLocal()
    try:
        assert_connected_to_test_db(session)
        session.execute(
            text(
                "TRUNCATE TABLE audit_logs, assessment_snapshots, evidence_reviews, evidence_documents, evidence_records, borrower_profiles, consent_records, users, roles "
                "RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
        yield session
    finally:
        session.rollback()
        assert_connected_to_test_db(session)
        session.execute(
            text(
                "TRUNCATE TABLE audit_logs, assessment_snapshots, evidence_reviews, evidence_documents, evidence_records, borrower_profiles, consent_records, users, roles "
                "RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
        session.close()


@pytest.fixture(autouse=True)
def _reset_login_rate_limiter() -> Generator[None, None, None]:
    from app.modules.auth.router import login_rate_limiter

    login_rate_limiter.reset()
    yield
    login_rate_limiter.reset()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
