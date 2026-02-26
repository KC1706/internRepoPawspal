from datetime import datetime
from enum import Enum
from typing import Annotated, Optional, List
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.common_enums import Species

class DoseTag(str, Enum):
    required = "required"
    booster = "booster"
    one_time = "one_time"
    optional = "optional"

class AgeUnit(str, Enum):
    weeks = "weeks"
    months = "months"
    years = "years"

class RecordSource(str, Enum):
    owner = "owner"
    provider = "provider"

class VaccinationStatus(str, Enum):
    completed = "completed"
    due = "due"
    upcoming = "upcoming"

class VaccineBase(BaseModel):
    vaccine_name: Annotated[str, Field(min_length=2, max_length=255)]
    species: Species
    description: Optional[str] = None
    manufacturer: Optional[str] = None
    is_active: bool = True

    @field_validator('species', mode='before')
    @classmethod
    def normalize_species(cls, v):
        """Convert species input to proper enum format (case-insensitive)"""
        if isinstance(v, str):
            normalized = v.capitalize()
            for species in Species:
                if species.value == normalized:
                    return species
            raise ValueError(f"Invalid species: {v}. Must be 'Dog' or 'Cat' (case-insensitive)")
        return v

class RoadmapBase(BaseModel):
    roadmap_name: Annotated[str, Field(min_length=2, max_length=255)]
    species: Species
    description: Optional[str] = None

    @field_validator('species', mode='before')
    @classmethod
    def normalize_species(cls, v):
        """Convert species input to proper enum format (case-insensitive)"""
        if isinstance(v, str):
            normalized = v.capitalize()
            for species in Species:
                if species.value == normalized:
                    return species
            raise ValueError(f"Invalid species: {v}. Must be 'Dog' or 'Cat' (case-insensitive)")
        return v

class StageBase(BaseModel):
    stage_order: Annotated[int, Field(ge=1)]
    stage_label: Annotated[str, Field(min_length=2, max_length=50)]
    dose_tag: DoseTag
    age_value: Annotated[int, Field(ge=0)]
    age_unit: AgeUnit
    note: Optional[str] = None

class VaccineCreate(VaccineBase):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "vaccine_name": "Rabies One",
            "species": "Dog",
            "description": "Standard rabies vaccine.",
            "manufacturer": "Merck",
            "is_active": True
        }
    })

class RoadmapCreate(RoadmapBase):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "roadmap_name": "Standard Puppy Protocol",
            "species": "Dog",
            "description": "Core vaccines for puppies."
        }
    })

class StageCreate(StageBase):
    vaccine_id: UUID
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "stage_order": 1,
            "stage_label": "Stage 1",
            "vaccine_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "dose_tag": "required",
            "age_value": 8,
            "age_unit": "weeks",
            "note": "First shot"
        }
    })

class FullRoadmapCreate(RoadmapCreate):
    stages: List[StageCreate]
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "roadmap_name": "Kitten Starter",
            "species": "Cat",
            "description": "For new kittens.",
            "stages": [
                {
                    "stage_order": 1,
                    "stage_label": "First Visit",
                    "vaccine_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "dose_tag": "required",
                    "age_value": 8,
                    "age_unit": "weeks",
                    "note": "FVRCP"
                }
            ]
        }
    })

class VaccineUpdate(BaseModel):
    vaccine_name: Optional[Annotated[str, Field(min_length=2, max_length=255)]] = None
    species: Optional[Species] = None
    description: Optional[str] = None
    manufacturer: Optional[str] = None
    is_active: Optional[bool] = None

class RoadmapUpdate(BaseModel):
    roadmap_name: Optional[Annotated[str, Field(min_length=2, max_length=255)]] = None
    description: Optional[str] = None

class StageUpdate(BaseModel):
    stage_order: Optional[int] = None
    stage_label: Optional[str] = None
    dose_tag: Optional[DoseTag] = None
    age_value: Optional[int] = None
    age_unit: Optional[AgeUnit] = None
    note: Optional[str] = None

class VaccineOut(VaccineBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime
    updated_at: datetime

class StageOut(StageBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    vaccine_id: UUID
    roadmap_id: UUID
    age_in_days: int
    vaccine: Optional[VaccineOut] = None

class RoadmapOut(RoadmapBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime
    updated_at: datetime
    stages: List[StageOut] = []

class VaccinationRecordCreate(BaseModel):
    """For creating vaccination records (both owner and provider)"""
    pet_id: UUID
    stage_id: UUID
    vaccination_date: datetime
    provider_name: str
    clinic_name: Optional[str] = None
    clinic_location: Optional[str] = None
    notes: Optional[str] = None
    image_paths: Optional[List[str]] = Field(None, max_length=6, description="List of up to 6 image paths/keys")
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "pet_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "stage_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "vaccination_date": "2024-01-15T10:30:00",
            "provider_name": "Dr. Smith",
            "clinic_name": "Happy Pets Clinic",
            "clinic_location": "123 Main St",
            "notes": "No adverse reactions",
            "image_paths": ["vaccinations/record1.jpg", "vaccinations/record2.jpg"]
        }
    })

class VaccinationRecordOut(BaseModel):
    """For returning vaccination record details"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    pet_id: UUID
    stage_id: UUID
    vaccination_date: datetime
    source: RecordSource
    provider_id: Optional[UUID] = None
    provider_name: str
    clinic_name: Optional[str] = None
    clinic_location: Optional[str] = None
    notes: Optional[str] = None
    image_paths: Optional[List[str]] = None
    created_at: datetime
    created_by: UUID
    
class PetStageWithStatus(BaseModel):
    """Stage info with vaccination status for a specific pet"""
    stage_id: UUID
    stage_order: int
    stage_label: str
    vaccine_id: UUID
    vaccine_name: str
    dose_tag: DoseTag
    age_value: int
    age_unit: AgeUnit
    age_in_days: int
    note: Optional[str] = None
    
    status: VaccinationStatus
    is_completed: bool
    vaccination_record: Optional[VaccinationRecordOut] = None
    
    model_config = ConfigDict(from_attributes=True)

class PetVaccinationTimeline(BaseModel):
    """Complete vaccination timeline for a pet"""
    pet_id: UUID
    pet_name: str
    pet_dob: Optional[datetime] = None
    pet_age_in_days: int
    species: str
    roadmap_id: UUID
    roadmap_name: str
    
    stages: List[PetStageWithStatus]
    
    total_stages: int
    completed_count: int
    due_count: int
    upcoming_count: int