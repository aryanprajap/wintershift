from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.domain import AuditLog


def record_audit_log(
    db: Session,
    organization_id: int,
    actor_user_id: Optional[int],
    action: str,
    resource_type: str,
    resource_id: str | int = "",
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Append an immutable audit log entry to the current database transaction."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details_json=details or {},
    )
    db.add(entry)
    return entry
