from uuid import UUID
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from . import crud, schemas
from app.core.dependencies import require_role, get_current_user
from app.config.database import get_db

router = APIRouter(prefix="/vaccinations", tags=["Admin Vaccinations"])

@router.post("/admin/vaccines", response_model=schemas.VaccineOut, summary="Create a new vaccine", description="Add a new vaccine to the global catalog.")
def create_vaccine(
    vaccine: schemas.VaccineCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.create_vaccine(db, vaccine)

@router.put("/admin/vaccines/{vaccine_id}", response_model=schemas.VaccineOut)
def update_vaccine(
    vaccine_id: UUID,
    vaccine: schemas.VaccineUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.update_vaccine(db, vaccine_id, vaccine)

@router.get("/admin/vaccines", response_model=List[schemas.VaccineOut])
def list_vaccines(
    species: Optional[str] = Query(None, description="Filter by species (e.g., Dog, Cat)"),
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.list_vaccines(db, species)

@router.delete("/admin/vaccines/{vaccine_id}")
def delete_vaccine(
    vaccine_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.delete_vaccine(db, vaccine_id)

@router.post("/admin/roadmaps", response_model=schemas.RoadmapOut)
def create_roadmap(
    roadmap: schemas.RoadmapCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.create_roadmap(db, roadmap)

@router.post("/admin/roadmaps/full", response_model=schemas.RoadmapOut, summary="Create full roadmap with stages")
def create_full_roadmap(
    roadmap: schemas.FullRoadmapCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.create_full_roadmap(db, roadmap)

@router.get("/admin/roadmaps", response_model=List[schemas.RoadmapOut])
def list_roadmaps(
    species: Optional[str] = Query(None, description="Filter by species"),
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    if species:
        species = species.capitalize()
    return crud.list_roadmaps(db, species)

@router.get("/admin/roadmaps/{roadmap_id}", response_model=schemas.RoadmapOut)
def get_roadmap(
    roadmap_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.get_roadmap_or_404(db, roadmap_id)

@router.put("/admin/roadmaps/{roadmap_id}", response_model=schemas.RoadmapOut)
def update_roadmap(
    roadmap_id: UUID,
    roadmap: schemas.RoadmapUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.update_roadmap(db, roadmap_id, roadmap)

@router.delete("/admin/roadmaps/{roadmap_id}")
def delete_roadmap(
    roadmap_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.delete_roadmap(db, roadmap_id)

@router.post("/admin/roadmaps/{roadmap_id}/stages", response_model=schemas.StageOut, summary="Add stage to roadmap")
def add_stage_to_roadmap(
    roadmap_id: UUID,
    stage: schemas.StageCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.add_stage(db, roadmap_id, stage)

@router.put("/admin/stages/{stage_id}", response_model=schemas.StageOut)
def update_stage(
    stage_id: UUID,
    stage: schemas.StageUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.update_stage(db, stage_id, stage)

@router.delete("/admin/stages/{stage_id}")
def remove_stage(
    stage_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin")),
):
    return crud.delete_stage(db, stage_id)

@router.get("/provider/pet/{pet_id}/timeline", response_model=schemas.PetVaccinationTimeline, description="Service providers can view complete vaccination roadmap with status for a specific pet")
def get_pet_timeline_provider(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("service_provider")),
):
    return crud.get_pet_vaccination_timeline(db, pet_id)

@router.post("/provider/record", response_model=schemas.VaccinationRecordOut, summary="Mark vaccination as completed", description="Service provider records a completed vaccination for a pet")
def create_vaccination_record_provider(
    record: schemas.VaccinationRecordCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("service_provider")),
):
    provider_id = current_user.user_id
    return crud.create_vaccination_record(
        db=db,
        record_data=record,
        source=crud.models.RecordSource.provider,
        created_by_user_id=provider_id,
        provider_id=provider_id
    )

@router.get("/owner/pet/{pet_id}/timeline", response_model=schemas.PetVaccinationTimeline, description="Pet owners can view their pet's vaccination roadmap with status")
def get_pet_timeline_owner(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("pet_owner")),
):
    from app.pet_owners.models import PetOwner
    
    pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    if pet.owner_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="You can only view your own pet's vaccination timeline")
    
    return crud.get_pet_vaccination_timeline(db, pet_id)

@router.post("/owner/record", response_model=schemas.VaccinationRecordOut, summary="Add past vaccination record", description="Pet owner adds a past vaccination record for their pet")
def create_vaccination_record_owner(
    record: schemas.VaccinationRecordCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("pet_owner")),
):
    from app.pet_owners.models import PetOwner
    
    pet = db.query(PetOwner).filter(PetOwner.pet_id == record.pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    if pet.owner_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="You can only add vaccination records for your own pets")
    
    owner_id = current_user.user_id
    return crud.create_vaccination_record(
        db=db,
        record_data=record,
        source=crud.models.RecordSource.owner,
        created_by_user_id=owner_id,
        provider_id=None
    )

@router.get("/owner/pet/{pet_id}/history", response_model=List[schemas.VaccinationRecordOut], description="Get all vaccination records for a pet")
def get_pet_vaccination_history(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("pet_owner")),
):
    from app.pet_owners.models import PetOwner
    
    pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    if pet.owner_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="You can only view your own pet's vaccination history")
    
    return crud.get_pet_vaccination_history(db, pet_id)