from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from uuid import UUID
from .models import PetOwner
from .schemas import PetCreate, PetUpdate
from datetime import date
from dateutil.relativedelta import relativedelta

def compute_age(dob: date):
    if not dob:
        return None
    today = date.today()
    delta = relativedelta(today, dob)
    return {"years": delta.years, "months": delta.months}

# ----------------- Pet CRUD -----------------
def create_pet(db: Session, pet_data: dict):
    try:
        pet = PetOwner(**pet_data)
        db.add(pet)
        db.commit()
        db.refresh(pet)
        # Compute and store age only if not present
        if pet.dob and not pet.age:
            pet.age = compute_age(pet.dob)
            db.commit()
            db.refresh(pet)
        return pet
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def get_pet_by_id(db: Session, pet_id: UUID):
    try:
        return db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def get_pets_by_owner(db: Session, owner_id: UUID):
    try:
        return db.query(PetOwner).filter(PetOwner.owner_id == owner_id).all()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def get_all_pets(db: Session):
    try:
        return db.query(PetOwner).all()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def update_pet(db: Session, pet_id: UUID, pet_data: dict):
    try:
        pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
        if not pet:
            return None
        dob_updated = False
        for key, value in pet_data.items():
            if key == 'dob' and value != getattr(pet, 'dob', None):
                dob_updated = True
            setattr(pet, key, value)
        # Recompute age only if dob was updated
        if dob_updated and pet.dob:
            pet.age = compute_age(pet.dob)
        db.commit()
        db.refresh(pet)
        return pet
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def delete_pet(db: Session, pet_id: UUID):
    try:
        pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
        if not pet:
            return False
        db.delete(pet)
        db.commit()
        return True
    except SQLAlchemyError as e:
        db.rollback()
        raise e

def get_all_pets_grouped_by_owner(db: Session):
    try:
        pets = get_all_pets(db)
        grouped = {}
        for pet in pets:
            owner_id = pet.owner_id
            if owner_id not in grouped:
                grouped[owner_id] = []
            grouped[owner_id].append(pet)
        return grouped
    except SQLAlchemyError as e:
        db.rollback()
        raise e
