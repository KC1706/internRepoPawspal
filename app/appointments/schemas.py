
from pydantic import BaseModel
from typing import Optional, Literal, List
from datetime import datetime

class AppointmentBase(BaseModel):
    ownerId: str
    petId: str
    providerId: str
    service_id: Optional[str] = None
    date: datetime
    time: datetime
    notes: Optional[str] = None
    status: Optional[str] = "pending"

class AppointmentCreate(BaseModel):
    pet_name: str
    service_id: str
    date: datetime
    time: datetime
    notes: Optional[str] = None

class Appointment(AppointmentBase):
    id: str
    created_at: Optional[datetime] = None
    providerName: Optional[str] = None
    petName: Optional[str] = None
    petDetails: Optional["PetInfo"] = None

    model_config = {
        "from_attributes": True
    }
# ----------------------------- 
class ProviderInfo(BaseModel):
    sp_id: str
    name: str
    email: str
    phone: Optional[str] = None
    clinic_name: str
    clinic_image_url: Optional[str] = None
    location: Optional[str] = None
    speciality: Optional[str] = None
    experience: Optional[int] = None
    image_url: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    
    model_config = {
        "from_attributes": True
    }

class VaccinationInfo(BaseModel):
    id: str
    vaccine_name: str
    date: datetime
    stage_label: str
    
    model_config = {
        "from_attributes": True
    }

# ----------------------------- 
# Pet Info
# ----------------------------- 
class PetInfo(BaseModel):
    petId: str
    name: str
    breed: Optional[str] = None
    color: Optional[str] = None
    dob: Optional[datetime] = None
    animalType: Optional[str] = None
    imagePath: Optional[str] = None
    temperament: Optional[str] = None
    gender: Optional[str] = None
    weight: Optional[float] = None
    species: Optional[str] = None
    age: Optional[dict] = None
    blood_group: Optional[str] = None
    vaccinations: List[VaccinationInfo] = []
    
    # Extra Details
    habits: Optional[str] = None
    food_habit: Optional[dict] = None
    exercise_habit: Optional[dict] = None
    brief_info: Optional[str] = None
    
    model_config = {
        "from_attributes": True
    }

# ----------------------------- 
# Owner Info
# ----------------------------- 
class OwnerInfo(BaseModel):
    user_id: str
    name: str
    email: Optional[str] = None
    mobile: Optional[str] = None
    role: str
    
    model_config = {
        "from_attributes": True
    }

# ----------------------------- 
# Full Appointment With Details
# ----------------------------- 
class AppointmentWithDetails(BaseModel):
    id: str
    ownerId: str
    petId: str
    providerId: str
    service_id: str
    service_name: Optional[str] = None
    price: Optional[int] = None
    date: datetime
    time: datetime
    notes: Optional[str] = None
    status: str
    comment: Optional[str] = None  # Will show provider's comment
    created_at: Optional[datetime] = None
    ownerDetails: Optional[OwnerInfo] = None
    petDetails: Optional[PetInfo] = None
    provider: Optional[ProviderInfo] = None
    
    model_config = {
        "from_attributes": True
    }

# ----------------------------- 
# Appointment Action Schema
# ----------------------------- 
class AppointmentAction(BaseModel):
    action: Literal["accept", "reject"]  # Only allow these values
    comment: Optional[str] = None  # Provider's comment for acceptance/rejection
    
    model_config = {
        "from_attributes": True
    }

# ----------------------------- 
# Revenue Analytics Schemas
# ----------------------------- 
class ServiceRevenueBreakdown(BaseModel):
    service_name: str
    appointment_count: int 
    completed_count: int   
    total_revenue: float      
    
    model_config = {
        "from_attributes": True
    }

class DailyRevenue(BaseModel):
    date: str  # Format: "2025-01-15"
    completed_appointments: int
    revenue: float
    
    model_config = {
        "from_attributes": True
    }

class WeeklyRevenue(BaseModel):
    week_start: str  # Format: "2025-01-08"
    week_end: str    # Format: "2025-01-14"
    week_number: int  # Week number of year (1-52)
    completed_appointments: int
    revenue: float
    
    model_config = {
        "from_attributes": True
    }

class MonthlyRevenue(BaseModel):
    month: str  # Format: "2025-01"
    month_name: str  # Format: "January 2025"
    completed_appointments: int
    revenue: float
    
    model_config = {
        "from_attributes": True
    }

class TimeBasedRevenueStats(BaseModel):
    provider_id: str
    provider_name: str
    total_revenue: float
    total_completed_appointments: int
    average_revenue_per_appointment: float
    service_breakdown: List[ServiceRevenueBreakdown]
    daily_revenue: List[DailyRevenue]
    weekly_revenue: List[WeeklyRevenue]
    monthly_revenue: List[MonthlyRevenue]
    start_date: str
    end_date: str
    
    model_config = {
        "from_attributes": True
    }
    
class AppointmentUpdate(BaseModel):
    pet_name: Optional[str] = None
    service_id: Optional[str] = None
    date: Optional[datetime] = None
    time: Optional[datetime] = None
    notes: Optional[str] = None
