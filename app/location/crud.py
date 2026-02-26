
from sqlalchemy.orm import Session
from sqlalchemy import func, distinct
from fastapi import HTTPException
from . import models, schemas
from uuid import UUID

# LOCATION CRUD
def get_all_locations(db: Session):
    return db.query(models.Location).all()

def create_location(db: Session, location: schemas.LocationCreate):
    existing = db.query(models.Location).filter(
        func.lower(models.Location.country) == location.country.lower(),
        func.lower(models.Location.state) == location.state.lower(),
        func.lower(models.Location.city) == location.city.lower(),
        func.lower(models.Location.area) == location.area.lower()
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Location already exists")
    new_location = models.Location(**location.model_dump())
    db.add(new_location)
    db.commit()
    db.refresh(new_location)
    return new_location

def update_location(db: Session, location_id: UUID, location: schemas.LocationUpdate):
    existing = db.query(models.Location).filter(models.Location.id == location_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Location not found")
    update_data = location.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields provided for update")
    for field, value in update_data.items():
        setattr(existing, field, value)
    db.commit()
    db.refresh(existing)
    return existing

def delete_location(db: Session, location_id: UUID):
    existing = db.query(models.Location).filter(models.Location.id == location_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Location not found")
    db.delete(existing)
    db.commit()
    return {"message": "Location deleted successfully"}

# DROPDOWN HELPERS
def get_all_countries(db: Session):
    """Get all unique countries"""
    countries = db.query(distinct(models.Location.country)).order_by(models.Location.country).all()
    return [country[0] for country in countries]

def get_states_by_country(db: Session, country: str):
    """Get all unique states for a given country"""
    states = db.query(distinct(models.Location.state)).filter(
        func.lower(models.Location.country) == country.lower()
    ).order_by(models.Location.state).all()
    return [state[0] for state in states]

def get_cities_by_state(db: Session, country: str, state: str):
    """Get all unique cities for a given country and state"""
    cities = db.query(distinct(models.Location.city)).filter(
        func.lower(models.Location.country) == country.lower(),
        func.lower(models.Location.state) == state.lower()
    ).order_by(models.Location.city).all()
    return [city[0] for city in cities]