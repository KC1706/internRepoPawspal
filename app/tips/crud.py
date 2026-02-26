import uuid
from sqlalchemy.orm import Session
from . import models, schemas
from datetime import datetime, timezone
import logging

def get_tips(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Tip).filter(models.Tip.is_published == True, models.Tip.pending_delete == False).offset(skip).limit(limit).all()


def get_all_tips(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Tip).offset(skip).limit(limit).all()

def get_tip(db: Session, tip_id: uuid.UUID):
    return db.query(models.Tip).filter(models.Tip.id == tip_id).first()

def get_public_tip(db: Session, tip_id: uuid.UUID):
    return db.query(models.Tip).filter(models.Tip.id == tip_id, models.Tip.is_published == True, models.Tip.pending_delete == False).first()

def create_tip(db: Session, tip: schemas.TipCreate, user_id, creator_role: str, creator_name: str, image_url: str = None):
    db_tip = models.Tip(
        user_id=user_id,
        name=tip.name,
        title=tip.title,
        description=tip.description,
        creator_role=creator_role,
        creator_name=creator_name,
        image_url=image_url,
        is_published=False
    )
    db.add(db_tip)
    db.commit()
    db.refresh(db_tip)
    return db_tip

def update_tip(db: Session, db_tip: models.Tip, tip_update: schemas.TipUpdate, image_url: str = None):
    if tip_update.title is not None:
        db_tip.title = tip_update.title
    if tip_update.description is not None:
        db_tip.description = tip_update.description
    if image_url:
        db_tip.image_url = image_url
    db.commit()
    db.refresh(db_tip)
    return db_tip

def delete_tip(db: Session, db_tip: models.Tip):
    db.delete(db_tip)
    db.commit()
    return True


def get_pending_tips(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Tip).filter(models.Tip.is_published == False).offset(skip).limit(limit).all()


def get_tips_by_user(db: Session, user_id, skip: int = 0, limit: int = 100):
    return db.query(models.Tip).filter(models.Tip.user_id == user_id).offset(skip).limit(limit).all()


def approve_tip(db: Session, tip_id: uuid.UUID):
    tip = db.query(models.Tip).filter(models.Tip.id == tip_id).first()
    if not tip:
        return None
    try:
        tip.is_published = True
        tip.published_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(tip)
        return tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to approve tip {tip_id}: {e}")
        raise


def request_update_tip(db: Session, db_tip: models.Tip, update_data: dict):
    try:
        db_tip.pending_update = update_data
        db.commit()
        db.refresh(db_tip)
        return db_tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to request update for tip {db_tip.id}: {e}")
        raise


def approve_update_tip(db: Session, tip_id: uuid.UUID):
    tip = db.query(models.Tip).filter(models.Tip.id == tip_id).first()
    if not tip or not tip.pending_update:
        return None
    try:
        pending = tip.pending_update
        if pending.get("title"):
            tip.title = pending["title"]
        if pending.get("description"):
            tip.description = pending["description"]
        if pending.get("image_url"):
            tip.image_url = pending["image_url"]
        tip.pending_update = None
        db.commit()
        db.refresh(tip)
        return tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to approve update for tip {tip_id}: {e}")
        raise


def reject_update_tip(db: Session, tip_id: uuid.UUID):
    tip = db.query(models.Tip).filter(models.Tip.id == tip_id).first()
    if not tip:
        return None
    try:
        tip.pending_update = None
        db.commit()
        db.refresh(tip)
        return tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to reject update for tip {tip_id}: {e}")
        raise


def request_delete_tip(db: Session, db_tip: models.Tip):
    try:
        db_tip.pending_delete = True
        db.commit()
        db.refresh(db_tip)
        return db_tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to request delete for tip {db_tip.id}: {e}")
        raise


def approve_delete_tip(db: Session, tip_id: uuid.UUID):
    tip = db.query(models.Tip).filter(models.Tip.id == tip_id).first()
    if not tip or not tip.pending_delete:
        return None
    try:
        db.delete(tip)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to approve delete for tip {tip_id}: {e}")
        raise


def reject_delete_tip(db: Session, tip_id: uuid.UUID):
    tip = db.query(models.Tip).filter(models.Tip.id == tip_id).first()
    if not tip:
        return None
    try:
        tip.pending_delete = False
        db.commit()
        db.refresh(tip)
        return tip
    except Exception as e:
        db.rollback()
        logging.error(f"Failed to reject delete for tip {tip_id}: {e}")
        raise


def get_tips_with_pending_actions(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Tip).filter(
        (models.Tip.pending_update.isnot(None)) | (models.Tip.pending_delete == True)
    ).offset(skip).limit(limit).all()