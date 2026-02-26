from sqlalchemy.orm import Session
from sqlalchemy import func, text
from fastapi import HTTPException
from . import models, schemas
from uuid import UUID

from . schemas import BreedUpdate
from uuid import UUID


def get_all_breeds(db: Session):
    return db.query(models.Breed).all()

def create_breed(db: Session, breed: schemas.BreedCreate):
    # Case-insensitive duplicate check
    existing = db.query(models.Breed).filter(
        func.lower(models.Breed.name) == breed.name.lower()
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Breed already exists")
    
    new_breed = models.Breed(**breed.model_dump())
    db.add(new_breed)
    db.commit()
    db.refresh(new_breed)
    return new_breed  # returns object with id

def update_breed(db: Session, breed_id: UUID, breed:BreedUpdate):
    existing = db.query(models.Breed).filter(models.Breed.id == breed_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Breed not found")
    
    # Case-insensitive duplicate check excluding current record
    if breed.name is not None:
        duplicate = db.query(models.Breed).filter(
            func.lower(models.Breed.name) == breed.name.lower(),
            models.Breed.id != breed_id
        ).first()
        if duplicate:
            raise HTTPException(status_code=400, detail="Another breed with this name already exists")
    
    for key, value in breed.model_dump().items():
        if value is not None:
            setattr(existing, key, value)
    
    db.commit()
    db.refresh(existing)
    return existing

def delete_breed(db: Session, breed_id:UUID):
    breed = db.query(models.Breed).filter(models.Breed.id == breed_id).first()
    if not breed:
        raise HTTPException(status_code=404, detail="Breed not found")

    db.delete(breed)
    db.commit()
    
    # Sequence reset removed: not needed for UUID primary key or missing sequence
    
    return {"message": "Breed deleted successfully"}