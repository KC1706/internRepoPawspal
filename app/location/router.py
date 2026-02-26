
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.config.database import get_db
from app.core.dependencies import require_role, get_current_user
from . import schemas, crud
from uuid import UUID

router = APIRouter(prefix="/api/admin/master/locations", tags=["Locations"])

# Global public endpoint for all users
public_router = APIRouter(prefix="/locations", tags=["Locations - Public"])

@public_router.get("/", response_model=list[schemas.Location])
def get_all_locations_public(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Get all locations - Public endpoint for authenticated users"""
    return crud.get_all_locations(db)

# Admin Location CRUD endpoints
@router.get("/", response_model=list[schemas.Location])
def get_locations(db: Session = Depends(get_db)):
    """Get all locations"""
    return crud.get_all_locations(db)

@router.post("/", response_model=schemas.Location)
def create_location(
    location: schemas.LocationCreate,
    db: Session = Depends(get_db),
    user=Depends(require_role("admin"))
):
    """Create a new location"""
    return crud.create_location(db, location)

@router.put("/{location_id}", response_model=schemas.Location)
def update_location(
    location_id: UUID,
    location: schemas.LocationUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("admin"))
):
    """Update an existing location"""
    return crud.update_location(db, location_id, location)

@router.delete("/{location_id}", dependencies=[Depends(require_role("admin"))])
def delete_location(location_id: UUID, db: Session = Depends(get_db)):
    """Delete a location"""
    return crud.delete_location(db, location_id)