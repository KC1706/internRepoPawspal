import logging
from typing import Optional, Any, Dict
from uuid import UUID
from sqlalchemy.orm import Session
from app.config.database import SessionLocal
from app.admin.models import AuditLog

logger = logging.getLogger(__name__)

def create_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor_id: Optional[UUID] = None,
    actor_email: Optional[str] = None,
    actor_role: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None
) -> None:
    """
    Synchronously create an audit log entry.
    """
    try:
        log_entry = AuditLog(
            actor_id=actor_id,
            actor_email=actor_email,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            details=details,
            ip_address=ip_address
        )
        db.add(log_entry)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to create audit log: {e}")

def log_action_task(
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor_id: Optional[UUID] = None,
    actor_email: Optional[str] = None,
    actor_role: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None
) -> None:
    """
    Background task wrapper for audit logging.
    Creates its own DB session.
    """
    db = SessionLocal()
    try:
        create_audit_log(
            db=db,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_id=actor_id,
            actor_email=actor_email,
            actor_role=actor_role,
            details=details,
            ip_address=ip_address
        )
    except Exception as e:
        logger.error(f"Error in background audit log task: {e}")
    finally:
        db.close()
