"""Central model registry imported by Alembic so all tables are discovered."""

from app.modules.auth.models import ConsentRecord, Role, User
from app.modules.borrowers.models import BorrowerProfile

__all__ = [
    "Role",
    "User",
    "ConsentRecord",
    "BorrowerProfile",
]
