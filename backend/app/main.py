from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import app.db.models  # noqa: F401
from app.core.config import settings
from app.db.session import check_database_connection, get_db
from app.modules.assessment.router import router as assessment_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.admin_router import router as admin_router
from app.modules.auth.consent_router import router as consent_router
from app.modules.auth.router import router as auth_router
from app.modules.borrowers.router import router as borrowers_router
from app.modules.evidence.admin_router import router as admin_evidence_router
from app.modules.evidence.router import router as evidence_router
from app.modules.verification.router import router as verification_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title=settings.APP_NAME,
        version="0.2.0",
        debug=settings.DEBUG,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["system"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "environment": settings.APP_ENV}

    @application.get("/health/db", tags=["system"])
    def database_health_check(db: Session = Depends(get_db)) -> dict[str, str]:
        try:
            if not check_database_connection(db):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Database connectivity check failed.",
                )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable.",
            ) from exc

        return {"status": "ok", "database": "connected"}

    application.include_router(auth_router)
    application.include_router(consent_router)
    application.include_router(borrowers_router)
    application.include_router(evidence_router)
    application.include_router(admin_evidence_router)
    application.include_router(verification_router)
    application.include_router(assessment_router)
    application.include_router(admin_router)
    application.include_router(audit_router)

    return application


app = create_app()
