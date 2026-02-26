from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import logging
from uuid import UUID
from . import models, schemas

logger = logging.getLogger(__name__)

def get_faqs(db: Session):
    return db.query(models.FAQ).order_by(models.FAQ.created_at.desc()).all()

def get_faq(db: Session, faq_id: UUID):
    return db.query(models.FAQ).filter(models.FAQ.id == faq_id).first()

def create_faq(db: Session, faq_data: schemas.FAQCreate):
    try:
        db_faq = models.FAQ(**faq_data.model_dump())
        db.add(db_faq)
        db.commit()
        db.refresh(db_faq)
        return db_faq
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create FAQ: {e}")
        raise

def update_faq(db: Session, db_faq: models.FAQ, faq_update: schemas.FAQUpdate):
    try:
        for key, value in faq_update.model_dump(exclude_unset=True).items():
            setattr(db_faq, key, value)
        db.commit()
        db.refresh(db_faq)
        return db_faq
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update FAQ {db_faq.id}: {e}")
        raise

def delete_faq(db: Session, db_faq: models.FAQ):
    try:
        db.delete(db_faq)
        db.commit()
        # Reset sequence if no FAQs remain
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete FAQ {db_faq.id}: {e}")
        raise