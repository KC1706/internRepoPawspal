from pydantic import BaseModel, field_validator, AnyUrl, Field
from typing import Optional, Any, Dict
from uuid import UUID
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from enum import Enum
from app.common_enums import Species

# -----------------------------
# Blood Group Enum
# -----------------------------
class BloodGroupEnum(str, Enum):
    A_pos: str = "A+"
    A_neg: str = "A-"
    B_pos: str = "B+"
    B_neg: str = "B-"
    AB_pos: str = "AB+"
    AB_neg: str = "AB-"
    O_pos : str= "O+"
    O_neg : str = "O-"


# -----------------------------
# Enums
# -----------------------------
class GenderEnum(str, Enum):
    MALE = "male"
    FEMALE = "female"


# -----------------------------
# Habit Models
# -----------------------------
class FoodHabit(BaseModel):
    morning: Optional[str] = None
    lunch: Optional[str] = None
    dinner: Optional[str] = None


class ExerciseHabit(BaseModel):
    morningWalkMins: Optional[int] = None
    eveningWalkMins: Optional[int] = None
    others: Optional[str] = None


class PetBase(BaseModel):
    # Mandatory fields
    pet_id: Optional[UUID] = None
    special_id: Optional[str] = None  # Made optional
    name: str
    breed: str
    species: Species  # Enum: Dog or Cat
    owner_id: Optional[UUID] = None  # Added for input flexibility

    # Optional fields
    gender: Optional[GenderEnum] = None
    weight: Optional[float] = None  # Weight in kg
    dob: Optional[date] = None
    temperament: Optional[str] = None
    color: Optional[str] = None
    brief_info: Optional[str] = None
    habits: Optional[str] = None
    food_habit: Optional[FoodHabit] = None
    exercise_habit: Optional[ExerciseHabit] = None
    image_path: Optional[str] = None
    video_path: Optional[str] = None
    geo_enabled: Optional[bool] = False
    geo_id: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    age: Optional[Dict[str, int]] = None

    blood_group: Optional[BloodGroupEnum] = None

    @field_validator('species', mode='before')
    @classmethod
    def normalize_species(cls, v):
        """Convert species input to proper enum format (case-insensitive)"""
        if isinstance(v, str):
            # Convert to title case: 'dog' -> 'Dog', 'cat' -> 'Cat'
            normalized = v.capitalize()
            # Try to match to enum
            for species in Species:
                if species.value == normalized:
                    return species
            raise ValueError(f"Invalid species: {v}. Must be 'Dog' or 'Cat' (case-insensitive)")
        return v

    class Config:
        from_attributes = True  # Pydantic v2 compatible

class PetCreate(PetBase):
    dob: date
    blood_group: Optional[BloodGroupEnum] = None


class PetUpdate(BaseModel):
    pet_id: Optional[UUID] = None
    special_id: Optional[str] = None
    name: Optional[str] = None
    breed: Optional[str] = None
    weight: Optional[float] = None  # Weight in kg
    species: Optional[str] = None
    owner_id: Optional[UUID] = None  # Added
    gender: Optional[GenderEnum] = None
    dob: Optional[date] = None
    temperament: Optional[str] = None
    color: Optional[str] = None
    brief_info: Optional[str] = None
    habits: Optional[str] = None
    food_habit: Optional[FoodHabit] = None
    exercise_habit: Optional[ExerciseHabit] = None
    image_path: Optional[str] = None
    video_path: Optional[str] = None
    geo_enabled: Optional[bool] = None
    geo_id: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    age: Optional[Dict[str, int]] = None
    blood_group: Optional[BloodGroupEnum] = None

    @field_validator('species', mode='before')
    @classmethod
    def normalize_species(cls, v):
        """Convert species input to proper enum format (case-insensitive)"""
        if isinstance(v, str):
            # Convert to title case: 'dog' -> 'Dog', 'cat' -> 'Cat'
            normalized = v.capitalize()
            # Try to match to enum
            for species in Species:
                if species.value == normalized:
                    return species
            raise ValueError(f"Invalid species: {v}. Must be 'Dog' or 'Cat' (case-insensitive)")
        return v

    class Config:
        from_attributes = True

class PetResponse(BaseModel):
    pet_id: UUID
    owner_id: UUID
    special_id: Optional[str] = None
    name: str
    breed: Optional[str] = None
    weight: Optional[float] = None
    species: Optional[str] = None

    dob: Optional[date]
    age: Optional[Dict[str, int]] = None

    gender: Optional[GenderEnum] = None
    temperament: Optional[str] = None
    color: Optional[str] = None
    brief_info: Optional[str] = None
    habits: Optional[str] = None
    food_habit: Optional[Dict[str, Any]] = None
    exercise_habit: Optional[Dict[str, Any]] = None
    image_path: Optional[str] = None
    video_path: Optional[str] = None
    geo_enabled: bool = False
    geo_id: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None

    blood_group: Optional[BloodGroupEnum] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_orm(cls, obj):
        data = obj.__dict__.copy()
        if not data.get("age") and getattr(obj, "dob", None):
            dob = getattr(obj, "dob", None)
            if dob:
                today = date.today()
                delta = relativedelta(today, dob)
                data["age"] = {"years": delta.years, "months": delta.months}
        return cls.model_validate(data)

class PetMiniResponse(BaseModel):
    pet_id: UUID
    name: str
    breed: str
    dob: Optional[date]
    species: str
    image_path: Optional[str]

    class Config:
        from_attributes = True
        
class PetOwnerProfileUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    profile_image_path: Optional[str] = None

# -----------------------------
# Pet Information with Vaccinations
# -----------------------------
class VaccinationRecordResponse(BaseModel):
    """Vaccination record response for pet info endpoint"""
    id: UUID
    vaccination_date: datetime
    vaccine_name: str
    stage_label: str
    dose_tag: str
    provider_name: str
    clinic_name: Optional[str] = None
    clinic_location: Optional[str] = None
    notes: Optional[str] = None
    image_paths: Optional[list[str]] = None
    source: str
    
    class Config:
        from_attributes = True

class PetInfoWithVaccinations(BaseModel):
    """Complete pet information including vaccination records"""
    # Pet Basic Info
    # Pet Basic Info
    pet_id: UUID
    owner_id: UUID
    name: str
    breed: Optional[str] = None
    species: Optional[str] = None
    weight: Optional[float] = None
    
    # Demographics
    gender: Optional[str] = None
    dob: Optional[date] = None
    age: Optional[Dict[str, int]] = None
    color: Optional[str] = None
    blood_group: Optional[str] = None
    
    # Details
    special_id: Optional[str] = None
    temperament: Optional[str] = None
    brief_info: Optional[str] = None
    habits: Optional[str] = None
    
    # Habits
    food_habit: Optional[Dict[str, Any]] = None
    exercise_habit: Optional[Dict[str, Any]] = None
    
    # Media
    image_path: Optional[str] = None
    video_path: Optional[str] = None
    
    # Location
    address: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    geo_enabled: Optional[bool] = False
    geo_id: Optional[str] = None
    
    # Vaccinations
    vaccinations: list[VaccinationRecordResponse] = []
    total_vaccinations: int = 0
    
    class Config:
        from_attributes = True

# -----------------------------
# Admin: Pet Owner List with All Details
# -----------------------------
class AdminPetOwnerDetails(BaseModel):
    """Complete pet owner information for admin dashboard"""
    # User Info
    user_id: UUID
    name: Optional[str] = None
    email: str
    mobile: Optional[str] = None
    role: str
    city: Optional[str] = None
    profile_image_path: Optional[str] = None
    
    # Account Status
    is_verified: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    # Registration & Notification
    registration_method: str = "unknown"  # "firebase_phone", "google_oauth", "unknown"
    has_fcm_token: bool = False
    fcm_token_preview: Optional[str] = None  # First 20 chars for security
    # Pet Statistics
    total_pets: int = 0
    pet_names: list[str] = []
    
    class Config:
        from_attributes = True

class AdminPetOwnerFullDetails(AdminPetOwnerDetails):
    """Deep detail view for a specific pet owner for administrative use"""
    # Override for full token visibility
    fcm_token: Optional[str] = Field(None, description="Full FCM token for push notification debugging")
    
    # Detailed pet info
    pets: list[PetResponse] = Field([], description="Full list of all pets owned by this user")
    
    class Config:
        from_attributes = True

class AdminPetOwnerListResponse(BaseModel):
    """Paginated admin response for pet owners"""
    total_count: int
    page: int
    page_size: int
    total_pages: int
    owners: list[AdminPetOwnerDetails]
    
    # Summary stats
    total_firebase_users: int = 0
    total_google_users: int = 0
    total_with_fcm: int = 0
    total_active: int = 0
    
    class Config:
        from_attributes = True
