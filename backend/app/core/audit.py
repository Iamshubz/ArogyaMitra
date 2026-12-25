from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record_audit_log(
    db: Session,
    actor_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[int] = None,
    details: Optional[str] = None,
) -> None:
    """Append an audit entry without storing passwords, tokens, or raw medical text."""
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action[:80],
            entity_type=entity_type[:60],
            entity_id=entity_id,
            details=(details or "")[:500] or None,
        )
    )
