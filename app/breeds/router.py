from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.config.database import get_db
from app.core.dependencies import require_role
from .schemas import BreedUpdate
from uuid import UUID

from . import schemas, crud

router = APIRouter(prefix="/breeds", tags=["Breeds"])

# ✅ Public — Everyone can GET
@router.get("/", response_model=list[schemas.Breed])
def get_all_breeds(db: Session = Depends(get_db)):
    return crud.get_all_breeds(db)

# Admin only — Create
@router.post("/", response_model=schemas.Breed)
def create_breed(
    breed: schemas.BreedCreate,
    db: Session = Depends(get_db),
    user=Depends(require_role("admin"))  # enforces admin
):
    return crud.create_breed(db, breed)

# Admin only — Update
@router.put("/{breed_id}", response_model=schemas.Breed)
def update_breed_by_id(
    breed_id: UUID,
    breed: BreedUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("admin"))
):
    return crud.update_breed(db, breed_id, breed)

@router.delete("/{breed_id}")
def delete_breed(
    breed_id: UUID,
    db: Session = Depends(get_db),
    user=Depends(require_role("admin"))
):
    return crud.delete_breed(db, breed_id)