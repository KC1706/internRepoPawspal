
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timezone
from uuid import UUID
from app.authentication.models import UsersRegistration, JWTBlacklist, RefreshToken


def get_or_create_user(
    db: Session,
    email: str,
    name: str,
    role: str,
    mobile: str = None
):
    """Create user if not exists (Firebase flow)"""
    user = db.query(UsersRegistration).filter(
        UsersRegistration.email == email
    ).first()

    if not user:
        user = UsersRegistration(
            email=email,
            name=name,
            role=role,
            mobile=mobile,
            is_verified=True,
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        db.refresh(user)
    else:
        # User exists: Sync missing details
        is_modified = False
        
        # Sync Name: if DB is empty but we have a name
        if name and (not user.name or user.name.strip() == ""):
            user.name = name
            is_modified = True
            
        # Sync Mobile: if DB is empty but we have a mobile
        if mobile and not user.mobile:
            user.mobile = mobile
            is_modified = True
        
        if is_modified:
            db.add(user)
            db.commit()
            db.refresh(user)

    return user


def get_user_by_id(db: Session, user_id: UUID):
    try:
        return db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def get_user_by_email(db: Session, email: str):
    try:
        return db.query(UsersRegistration).filter(UsersRegistration.email == email).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def get_user_by_mobile(db: Session, mobile: str):
    try:
        return db.query(UsersRegistration).filter(UsersRegistration.mobile == mobile).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def block_user(db: Session, user_id: UUID):
    try:
        user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
        if not user:
            return None
        if not user.is_active:
            return None  # Already blocked

        user.is_active = False
        db.commit()
        db.refresh(user)
        return user
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def unblock_user(db: Session, user_id: UUID):
    try:
        user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
        if not user:
            return None
        if user.is_active:
            return None  # Already active

        user.is_active = True
        db.commit()
        db.refresh(user)
        return user
    except SQLAlchemyError as e:
        db.rollback()
        raise e


# --- Token management (blacklist) ---
def blacklist_token(db: Session, token: str, expires_at: datetime, user_id: UUID = None):
    try:
        entry = JWTBlacklist(token=token, expires_at=expires_at, user_id=user_id)
        db.add(entry)
        db.commit()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def is_token_blacklisted(db: Session, token: str) -> bool:
    try:
        return db.query(JWTBlacklist).filter(JWTBlacklist.token == token).first() is not None
    except SQLAlchemyError as e:
        db.rollback()
        raise e


# --- Refresh Token Management ---
def store_refresh_token(db: Session, token: str, user_id: UUID, expires_at: datetime):
    try:
        rt = RefreshToken(token=token, user_id=user_id, expires_at=expires_at)
        db.add(rt)
        db.commit()
        db.refresh(rt)
        return rt
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def get_refresh_token(db: Session, token: str):
    try:
        return db.query(RefreshToken).filter(
            RefreshToken.token == token,
            RefreshToken.revoked == False
        ).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def revoke_refresh_token(db: Session, token: str):
    try:
        rt = db.query(RefreshToken).filter(RefreshToken.token == token).first()
        if rt:
            rt.revoked = True
            db.commit()
    except SQLAlchemyError as e:
        db.rollback()
        raise e


def revoke_all_user_tokens(db: Session, user_id: UUID) -> int:
    """
    Revoke all refresh tokens for a user in a single query.
    Returns the number of tokens revoked.
    """
    try:
        count = db.query(RefreshToken).filter(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked == False
        ).update({"revoked": True})
        db.commit()
        return count
    except SQLAlchemyError as e:
        db.rollback()
        raise e
