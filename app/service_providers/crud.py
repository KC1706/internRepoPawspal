from sqlalchemy.orm import Session
from uuid import UUID
from sqlalchemy.exc import SQLAlchemyError
from . import models

# -----------------------------
# GET Service Provider by UUID
# -----------------------------
def get_service_provider_by_id(db: Session, sp_id: UUID):
    try:
        return db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# GET All Service Providers
# -----------------------------
def get_all_service_providers(db: Session):
    try:
        return db.query(models.ServiceProvider).all()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# GET Service Provider by Email
# -----------------------------
def get_service_provider_by_email(db: Session, email: str):
    try:
        return db.query(models.ServiceProvider).filter(models.ServiceProvider.email == email).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# CREATE Service Provider
# -----------------------------
def create_service_provider(db: Session, sp_data: dict):
    try:
        sp = models.ServiceProvider(**sp_data)
        db.add(sp)
        db.commit()
        db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# CREATE Service Provider from User
# -----------------------------
def create_service_provider_from_user(db: Session, user):
    """
    Create a service provider entry from a UsersRegistration instance if role is service_provider.
    """
    from .models import ServiceProvider
    if getattr(user, "role", None) == "service_provider":
        sp_data = {
            "sp_id": user.user_id,
            "name": user.name,
            "email": user.email,
            "phone": getattr(user, "mobile", None),
            "status": "pending"
        }
        # Only create if not already exists
        existing = db.query(ServiceProvider).filter(ServiceProvider.sp_id == user.user_id).first()
        if not existing:
            sp = ServiceProvider(**sp_data)
            db.add(sp)
            db.commit()
            db.refresh(sp)
            return sp
        return existing
    return None

# -----------------------------
# APPROVE Service Provider
# -----------------------------
def approve_service_provider(db: Session, sp_id: UUID):
    try:
        sp = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if sp:
            sp.status = "approved"
            db.commit()
            db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# UPDATE Service Provider
# -----------------------------
def update_service_provider(db: Session, sp_id: UUID, update_data: dict):
    try:
        sp = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if not sp:
            return None

        for key, value in update_data.items():
            if hasattr(sp, key):
                setattr(sp, key, value)

        db.commit()
        db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# DECLINE Service Provider
# -----------------------------
def decline_service_provider(db: Session, sp_id: UUID):
    try:
        sp = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if sp:
            sp.status = "declined"
            db.commit()
            db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# BLOCK Service Provider
# -----------------------------
def block_service_provider(db: Session, sp_id: UUID):
    try:
        sp = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if sp:
            sp.status = "blocked"
            db.commit()
            db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# UNBLOCK Service Provider
# -----------------------------
def unblock_service_provider(db: Session, sp_id: UUID):
    try:
        sp = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if sp:
            sp.status = "approved"  # Assuming unblock sets back to approved
            db.commit()
            db.refresh(sp)
        return sp
    except SQLAlchemyError as e:
        db.rollback()
        raise e