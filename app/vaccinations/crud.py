from sqlalchemy.orm import Session, joinedload
from sqlalchemy import asc
from typing import List, Optional
from uuid import UUID
from datetime import datetime, timezone
from datetime import timedelta, date
from fastapi import HTTPException
from . import models, schemas

def calculate_age_in_days(value: int, unit: models.AgeUnit) -> int:
    if unit == models.AgeUnit.weeks:
        return value * 7
    elif unit == models.AgeUnit.months:
        return value * 30
    elif unit == models.AgeUnit.years:
        return value * 365
    return value

def list_vaccines(db: Session, species: Optional[str] = None) -> List[models.Vaccines]:
    query = db.query(models.Vaccines).filter(models.Vaccines.is_active == True)
    if species:
        query = query.filter(models.Vaccines.species == species)
    return query.order_by(models.Vaccines.vaccine_name).all()

def get_vaccine_or_404(db: Session, vaccine_id: UUID) -> models.Vaccines:
    vaccine = db.query(models.Vaccines).filter(models.Vaccines.id == vaccine_id).first()
    if not vaccine:
        raise HTTPException(status_code=404, detail="Vaccine not found")
    return vaccine

def create_vaccine(db: Session, vaccine: schemas.VaccineCreate) -> models.Vaccines:
    db_vaccine = models.Vaccines(
        vaccine_name=vaccine.vaccine_name,
        species=vaccine.species,
        description=vaccine.description,
        manufacturer=vaccine.manufacturer,
        is_active=vaccine.is_active
    )
    db.add(db_vaccine)
    db.commit()
    db.refresh(db_vaccine)
    return db_vaccine

def update_vaccine(db: Session, vaccine_id: UUID, update_data: schemas.VaccineUpdate) -> models.Vaccines:
    db_vaccine = get_vaccine_or_404(db, vaccine_id)
    
    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(db_vaccine, key, value)
    
    db.commit()
    db.refresh(db_vaccine)
    return db_vaccine

def delete_vaccine(db: Session, vaccine_id: UUID):
    from sqlalchemy.exc import IntegrityError
    
    db_vaccine = get_vaccine_or_404(db, vaccine_id)
    
    from .models import RoadmapStage
    stage_count = db.query(RoadmapStage).filter(RoadmapStage.vaccine_id == vaccine_id).count()
    
    if stage_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete vaccine. It is currently used in {stage_count} roadmap stage(s). Please remove it from all roadmaps first or deactivate it instead."
        )
    
    try:
        from app.services.models import Service
        service_count = db.query(Service).filter(Service.vaccine_id == vaccine_id).count()
        if service_count > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete vaccine. It is currently used in {service_count} service(s). Please remove it from all services first or deactivate it instead."
            )
    except:
        pass
    
    try:
        db.delete(db_vaccine)
        db.commit()
        return {"message": "Vaccine deleted successfully"}
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Cannot delete vaccine. It is still referenced by other records. Please deactivate it instead or remove all references first."
        )

def list_roadmaps(db: Session, species: Optional[str] = None) -> List[models.VaccinationRoadmap]:
    query = db.query(models.VaccinationRoadmap)
    if species:
        query = query.filter(models.VaccinationRoadmap.species == species)
    return query.order_by(models.VaccinationRoadmap.created_at.desc()).all()

def get_roadmap_or_404(db: Session, roadmap_id: UUID) -> models.VaccinationRoadmap:
    roadmap = db.query(models.VaccinationRoadmap).options(
        joinedload(models.VaccinationRoadmap.stages).joinedload(models.RoadmapStage.vaccine)
    ).filter(models.VaccinationRoadmap.id == roadmap_id).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    roadmap.stages = sorted(roadmap.stages, key=lambda x: x.age_in_days)
    return roadmap

def create_roadmap(db: Session, roadmap: schemas.RoadmapCreate) -> models.VaccinationRoadmap:
    db_roadmap = models.VaccinationRoadmap(
        roadmap_name=roadmap.roadmap_name,
        species=roadmap.species,
        description=roadmap.description
    )
    db.add(db_roadmap)
    db.commit()
    db.refresh(db_roadmap)
    return db_roadmap

def update_roadmap(db: Session, roadmap_id: UUID, update_data: schemas.RoadmapUpdate) -> models.VaccinationRoadmap:
    db_roadmap = get_roadmap_or_404(db, roadmap_id)
    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(db_roadmap, key, value)
    db.commit()
    db.refresh(db_roadmap)
    return db_roadmap

def delete_roadmap(db: Session, roadmap_id: UUID):
    db_roadmap = get_roadmap_or_404(db, roadmap_id)
    db.delete(db_roadmap)
    db.commit()
    return {"message": "Roadmap deleted successfully"}

def add_stage(db: Session, roadmap_id: UUID, stage: schemas.StageCreate) -> models.RoadmapStage:
    get_roadmap_or_404(db, roadmap_id)
    get_vaccine_or_404(db, stage.vaccine_id)

    if stage.stage_order < 1:
        raise HTTPException(status_code=422, detail="stage_order must be greater than or equal to 1")

    age_in_days = calculate_age_in_days(stage.age_value, stage.age_unit)

    db_stage = models.RoadmapStage(
        roadmap_id=roadmap_id,
        vaccine_id=stage.vaccine_id,
        stage_order=stage.stage_order,
        stage_label=stage.stage_label,
        dose_tag=stage.dose_tag,
        age_value=stage.age_value,
        age_unit=stage.age_unit,
        age_in_days=age_in_days,
        note=stage.note
    )
    db.add(db_stage)
    db.commit()
    db.refresh(db_stage)
    return db_stage

def update_stage(db: Session, stage_id: UUID, update_data: schemas.StageUpdate) -> models.RoadmapStage:
    db_stage = db.query(models.RoadmapStage).filter(models.RoadmapStage.id == stage_id).first()
    if not db_stage:
        raise HTTPException(status_code=404, detail="Stage not found")

    update_dict = update_data.model_dump(exclude_unset=True)

    # Validate stage_order if being updated
    if 'stage_order' in update_dict and update_dict['stage_order'] is not None:
        if update_dict['stage_order'] < 1:
            raise HTTPException(status_code=422, detail="stage_order must be greater than or equal to 1")

    if 'age_value' in update_dict or 'age_unit' in update_dict:
        new_val = update_dict.get('age_value', db_stage.age_value)
        new_unit = update_dict.get('age_unit', db_stage.age_unit)
        update_dict['age_in_days'] = calculate_age_in_days(new_val, new_unit)

    for key, value in update_dict.items():
        setattr(db_stage, key, value)

    db.commit()
    db.refresh(db_stage)
    return db_stage

def delete_stage(db: Session, stage_id: UUID):
    db_stage = db.query(models.RoadmapStage).filter(models.RoadmapStage.id == stage_id).first()
    if not db_stage:
        raise HTTPException(status_code=404, detail="Stage not found")
    
    db.delete(db_stage)
    db.commit()
    return {"message": "Stage deleted successfully"}

def create_full_roadmap(db: Session, full_roadmap: schemas.FullRoadmapCreate) -> models.VaccinationRoadmap:
    db_roadmap = models.VaccinationRoadmap(
        roadmap_name=full_roadmap.roadmap_name,
        species=full_roadmap.species,
        description=full_roadmap.description
    )
    db.add(db_roadmap)
    db.flush()

    for stage in full_roadmap.stages:
        age_in_days = calculate_age_in_days(stage.age_value, stage.age_unit)
        db_stage = models.RoadmapStage(
            roadmap_id=db_roadmap.id,
            vaccine_id=stage.vaccine_id,
            stage_order=stage.stage_order,
            stage_label=stage.stage_label,
            dose_tag=stage.dose_tag,
            age_value=stage.age_value,
            age_unit=stage.age_unit,
            age_in_days=age_in_days,
            note=stage.note
        )
        db.add(db_stage)
    
    db.commit()
    db.refresh(db_roadmap)
    
    return get_roadmap_or_404(db, db_roadmap.id)


def calculate_pet_age_in_days(pet_dob: Optional[datetime]) -> int:
    from datetime import datetime, timezone, date
    if not pet_dob:
        return 0
    now = datetime.now(timezone.utc)
    if isinstance(pet_dob, date) and not isinstance(pet_dob, datetime):
        pet_dob = datetime.combine(pet_dob, datetime.min.time()).replace(tzinfo=timezone.utc)
    else:
        pet_dob = pet_dob.replace(tzinfo=timezone.utc) if pet_dob.tzinfo is None else pet_dob
    delta = now - pet_dob
    return max(0, delta.days)

def determine_vaccination_status(pet_dob: Optional[datetime], stage_age_days: int, is_completed: bool) -> schemas.VaccinationStatus:
    if is_completed:
        return schemas.VaccinationStatus.completed
    
    if not pet_dob:
        return schemas.VaccinationStatus.upcoming
    
    
    now = datetime.now(timezone.utc)
    if isinstance(pet_dob, date) and not isinstance(pet_dob, datetime):
        pet_dob_aware = datetime.combine(pet_dob, datetime.min.time()).replace(tzinfo=timezone.utc)
    else:
        pet_dob_aware = pet_dob.replace(tzinfo=timezone.utc) if pet_dob.tzinfo is None else pet_dob
    
    vaccination_due_date = pet_dob_aware + timedelta(days=stage_age_days)
    
    if vaccination_due_date > now:
        return schemas.VaccinationStatus.upcoming
    else:
        return schemas.VaccinationStatus.due

def create_vaccination_record(
    db: Session,
    record_data: schemas.VaccinationRecordCreate,
    source: models.RecordSource,
    created_by_user_id: UUID,
    provider_id: Optional[UUID] = None
) -> models.PetVaccinationRecord:
    from datetime import datetime
    
    from app.pet_owners.models import PetOwner
    pet = db.query(PetOwner).filter(PetOwner.pet_id == record_data.pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    stage = db.query(models.RoadmapStage).filter(models.RoadmapStage.id == record_data.stage_id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="Vaccination stage not found")
    
    existing = db.query(models.PetVaccinationRecord).filter(
        models.PetVaccinationRecord.pet_id == record_data.pet_id,
        models.PetVaccinationRecord.stage_id == record_data.stage_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Vaccination record already exists for this pet and stage. Cannot add duplicate."
        )
    
    vaccination_date_aware = record_data.vaccination_date.replace(tzinfo=timezone.utc) if record_data.vaccination_date.tzinfo is None else record_data.vaccination_date
    now = datetime.now(timezone.utc)
    if vaccination_date_aware > now:
        raise HTTPException(status_code=400, detail="Vaccination date cannot be in the future")
    
    if source == models.RecordSource.owner and pet.dob:
        pet_dob_datetime = datetime.combine(pet.dob, datetime.min.time()).replace(tzinfo=timezone.utc)
        pet_age_at_vaccination = (vaccination_date_aware - pet_dob_datetime).days
        if pet_age_at_vaccination < 0:
            raise HTTPException(status_code=400, detail="Vaccination date is before pet's date of birth")
    
    db_record = models.PetVaccinationRecord(
        pet_id=record_data.pet_id,
        stage_id=record_data.stage_id,
        vaccination_date=record_data.vaccination_date,
        source=source,
        provider_id=provider_id,
        provider_name=record_data.provider_name,
        clinic_name=record_data.clinic_name,
        clinic_location=record_data.clinic_location,
        notes=record_data.notes,
        image_paths=record_data.image_paths,
        created_by=created_by_user_id
    )
    
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    return db_record

def get_pet_vaccination_timeline(db: Session, pet_id: UUID) -> schemas.PetVaccinationTimeline:
    from app.pet_owners.models import PetOwner
    from datetime import datetime, timezone
    
    pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    pet_age_days = calculate_pet_age_in_days(pet.dob)
    
    roadmap = db.query(models.VaccinationRoadmap).filter(
        models.VaccinationRoadmap.species == pet.species
    ).first()
    
    if not roadmap:
        raise HTTPException(
            status_code=404,
            detail=f"No vaccination roadmap found for species: {pet.species.value if pet.species else 'Unknown'}"
        )
    
    stages = db.query(models.RoadmapStage).filter(
        models.RoadmapStage.roadmap_id == roadmap.id
    ).order_by(models.RoadmapStage.stage_order).all()
    
    records = db.query(models.PetVaccinationRecord).filter(
        models.PetVaccinationRecord.pet_id == pet_id
    ).all()
    records_by_stage = {rec.stage_id: rec for rec in records}
    
    stages_with_status = []
    completed_count = 0
    due_count = 0
    upcoming_count = 0
    
    for stage in stages:
        vaccine = db.query(models.Vaccines).filter(models.Vaccines.id == stage.vaccine_id).first()
        
        record = records_by_stage.get(stage.id)
        is_completed = record is not None
        
        status = determine_vaccination_status(pet.dob, stage.age_in_days, is_completed)
        
        if status == schemas.VaccinationStatus.completed:
            completed_count += 1
        elif status == schemas.VaccinationStatus.due:
            due_count += 1
        else:
            upcoming_count += 1
        
        stage_status = schemas.PetStageWithStatus(
            stage_id=stage.id,
            stage_order=stage.stage_order,
            stage_label=stage.stage_label,
            vaccine_id=stage.vaccine_id,
            vaccine_name=vaccine.vaccine_name if vaccine else "Unknown",
            dose_tag=stage.dose_tag,
            age_value=stage.age_value,
            age_unit=stage.age_unit,
            age_in_days=stage.age_in_days,
            note=stage.note,
            status=status,
            is_completed=is_completed,
            vaccination_record=schemas.VaccinationRecordOut.model_validate(record) if record else None
        )
        stages_with_status.append(stage_status)
    
    timeline = schemas.PetVaccinationTimeline(
        pet_id=pet.pet_id,
        pet_name=pet.name,
        pet_dob=pet.dob,
        pet_age_in_days=pet_age_days,
        species=pet.species.value if pet.species else "Unknown",
        roadmap_id=roadmap.id,
        roadmap_name=roadmap.roadmap_name,
        stages=stages_with_status,
        total_stages=len(stages),
        completed_count=completed_count,
        due_count=due_count,
        upcoming_count=upcoming_count
    )
    
    return timeline

def get_pet_vaccination_history(db: Session, pet_id: UUID) -> List[models.PetVaccinationRecord]:
    from app.pet_owners.models import PetOwner
    
    pet = db.query(PetOwner).filter(PetOwner.pet_id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    
    records = db.query(models.PetVaccinationRecord).filter(
        models.PetVaccinationRecord.pet_id == pet_id
    ).order_by(models.PetVaccinationRecord.vaccination_date.desc()).all()
    
    return records