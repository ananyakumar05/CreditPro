from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogEntry(BaseModel):
    id: uuid.UUID
    occurred_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    actor_role: str
    actor_email: str | None
    subject_user_id: uuid.UUID | None
    subject_email: str | None
    details: dict[str, Any]


class AuditLogPage(BaseModel):
    items: list[AuditLogEntry]
    total: int
    limit: int
    offset: int
