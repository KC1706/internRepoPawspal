from sqlalchemy.orm import Session
from typing import Optional
from uuid import UUID
from . import models, schemas
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

def get_blogs(db: Session, skip: int = 0, limit: int = 10):
    return db.query(models.Blog).filter(models.Blog.is_published == True, models.Blog.pending_delete == False).offset(skip).limit(limit).all()

def get_blog(db: Session, blog_id: UUID):
    return db.query(models.Blog).filter(models.Blog.id == blog_id).first()

def get_public_blog(db: Session, blog_id: UUID):
    return db.query(models.Blog).filter(models.Blog.id == blog_id, models.Blog.is_published == True, models.Blog.pending_delete == False).first()


def get_pending_blogs(db: Session, skip: int = 0, limit: int = 10):
    return db.query(models.Blog).filter(models.Blog.is_published == False).offset(skip).limit(limit).all()


def get_blogs_by_user(db: Session, user_id, skip: int = 0, limit: int = 10):
    return db.query(models.Blog).filter(models.Blog.user_id == user_id).offset(skip).limit(limit).all()

def create_blog(db: Session, blog: schemas.BlogCreate, user_id: str, author: str, image_path: Optional[str] = None):
    try:
        db_blog = models.Blog(**blog.dict(), user_id=user_id, author=author, image=image_path, is_published=False)
        db.add(db_blog)
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create blog: {e}")
        raise

def update_blog(db: Session, blog_id: UUID, blog: schemas.BlogUpdate, image_path: Optional[str] = None):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog: return None
    try:
        for key, value in blog.dict(exclude_unset=True).items():
            if key == "name":
                continue
            setattr(db_blog, key, value)
        if image_path:
            db_blog.image = image_path
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update blog {blog_id}: {e}")
        raise

def approve_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return None
    try:
        db_blog.is_published = True
        db_blog.published_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to approve blog {blog_id}: {e}")
        raise

def delete_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return False
    try:
        db.delete(db_blog)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete blog {blog_id}: {e}")
        raise


def request_update_blog(db: Session, blog_id: UUID, update_data: dict):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return None
    try:
        db_blog.pending_update = update_data
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to request update for blog {blog_id}: {e}")
        raise


def approve_update_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog or not db_blog.pending_update:
        return None
    try:
        pending = db_blog.pending_update
        if pending.get("title"):
            db_blog.title = pending["title"]
        if pending.get("description"):
            db_blog.description = pending["description"]
        if pending.get("image"):
            db_blog.image = pending["image"]
        db_blog.pending_update = None
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to approve update for blog {blog_id}: {e}")
        raise


def reject_update_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return None
    try:
        db_blog.pending_update = None
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to reject update for blog {blog_id}: {e}")
        raise


def request_delete_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return None
    try:
        db_blog.pending_delete = True
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to request delete for blog {blog_id}: {e}")
        raise


def approve_delete_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog or not db_blog.pending_delete:
        return None
    try:
        db.delete(db_blog)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to approve delete for blog {blog_id}: {e}")
        raise


def reject_delete_blog(db: Session, blog_id: UUID):
    db_blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    if not db_blog:
        return None
    try:
        db_blog.pending_delete = False
        db.commit()
        db.refresh(db_blog)
        return db_blog
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to reject delete for blog {blog_id}: {e}")
        raise


def get_blogs_with_pending_actions(db: Session, skip: int = 0, limit: int = 10):
    return db.query(models.Blog).filter(
        (models.Blog.pending_update.isnot(None)) | (models.Blog.pending_delete == True)
    ).offset(skip).limit(limit).all()