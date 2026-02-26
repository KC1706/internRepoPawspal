from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_
from fastapi import HTTPException, status
from typing import List, Optional
from uuid import UUID
from uuid import UUID
from . import models, schemas
from app.service_providers.models import ServiceProvider

def get_category(db: Session, category_id: UUID):
    return db.query(models.Category).filter(models.Category.category_id == category_id).first()

def get_category_by_name(db: Session, name: str):
    return db.query(models.Category).filter(models.Category.name == name).first()

def get_categories(db: Session):
    return db.query(models.Category).all()

def create_category(db: Session, category: schemas.CategoryCreate):
    db_category = models.Category(
        name=category.name,
        description=category.description,
        image_url=str(category.image_url) if category.image_url else None,
        commission_rate=category.commission_rate
    )
    try:
        db.add(db_category)
        db.commit()
        db.refresh(db_category)
        return db_category
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category with name '{category.name}' already exists."
        )

def update_category(db: Session, category_id: UUID, category_update: schemas.CategoryUpdate):
    db_category = get_category(db, category_id)
    if not db_category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with id {category_id} not found."
        )

    # Check for name duplication if name is being updated
    if category_update.name and category_update.name != db_category.name:
        existing_category = get_category_by_name(db, category_update.name)
        if existing_category:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Category with name '{category_update.name}' already exists."
            )

    update_data = category_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_category, key, value)
    
    # Handle explicit image_url conversion if needed, though pydantic handles mostly
    if 'image_url' in update_data and update_data['image_url']:
         setattr(db_category, 'image_url', str(update_data['image_url']))

    try:
        db.commit()
        db.refresh(db_category)
        return db_category
    except IntegrityError: # Catch any other integrity errors
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Update failed due to database constraint violation."
        )

def delete_category(db: Session, category_id: UUID):
    db_category = get_category(db, category_id)
    if not db_category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with id {category_id} not found."
        )
    
    db.delete(db_category)
    db.commit()
    return db_category

def get_providers_by_category(db: Session, category_id: UUID):
    from app.services.models import Service # Import here to avoid circular dependency
    
    # First check if category exists
    category = get_category(db, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with id {category_id} not found."
        )
    
    # Fetch approved service providers who offer at least one service in this category
    # Logic: Union of (Linked Services) OR (Matching Speciality String - Legacy/Fallback)
    
    # Optimize: Use a single query with OR condition to handle both cases efficiently
    # This reduces DB roundtrips and lets the DB optimize the execution plan
    return db.query(ServiceProvider).outerjoin(Service).filter(
        ServiceProvider.status == "approved",
        or_(
            Service.category_id == category_id,
            ServiceProvider.speciality.ilike(category.name)
        )
    ).distinct().all()
