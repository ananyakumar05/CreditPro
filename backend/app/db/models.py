"""Central model registry imported by Alembic so all tables are discovered."""

from app.modules.assessment.models import AssessmentSnapshot
from app.modules.audit.models import AuditLog
from app.modules.auth.models import ConsentRecord, Role, User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord
from app.modules.verification.models import EvidenceReview

__all__ = [
    "Role",
    "User",
    "ConsentRecord",
    "BorrowerProfile",
    "AuditLog",
    "EvidenceRecord",
    "EvidenceDocument",
    "EvidenceReview",
    "AssessmentSnapshot",
]
