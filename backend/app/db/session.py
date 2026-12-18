from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine for the given PostgreSQL connection URL."""
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    return create_engine(database_url, pool_pre_ping=True)


engine: Engine | None = (
    create_db_engine(settings.DATABASE_URL) if settings.DATABASE_URL else None
)
SessionLocal = (
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    """Verify PostgreSQL connectivity by executing a lightweight SELECT 1 query."""
    result = db.execute(text("SELECT 1")).scalar_one()
    return result == 1
