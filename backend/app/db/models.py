"""Central model registry imported by Alembic so all tables are discovered."""

from app.modules.audit.models import AuditLog
from app.modules.auth.models import ConsentRecord, Role, User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord

__all__ = [
    "Role",
    "User",
    "ConsentRecord",
    "BorrowerProfile",
    "AuditLog",
    "EvidenceRecord",
    "EvidenceDocument",
]
