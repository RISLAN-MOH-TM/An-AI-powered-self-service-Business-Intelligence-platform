from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record_audit_event(
    db: Session,
    event_type: str,
    user_id: Optional[str] = None,
    resource_type: str = "",
    resource_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        event_details_json=details or {},
    )
    db.add(entry)
    db.flush()
    return entry
