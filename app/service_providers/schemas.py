from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

# Base Service Provider Schema
class ServiceProviderBase(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    description: Optional[str] = None
    experience: Optional[int] = None
    profile_image_path: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_image_path: Optional[str] = None
    location: Optional[str] = None
    speciality: Optional[str] = None
    status: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    average_rating: float = 0.0
    total_reviews: int = 0

# Create Schema (for POST requests)
class ServiceProviderCreate(ServiceProviderBase):
    pass

# Update Schema (for PUT requests, all fields optional)
class ServiceProviderUpdate(ServiceProviderBase):
    pass

# Response Schema (for API responses)
class ServiceProviderResponse(ServiceProviderBase):
    sp_id: UUID
    average_rating: float = 0.0
    total_reviews: int = 0

    class Config:
        from_attributes = True  # Allows conversion from SQLAlchemy models

# -----------------------------
# Nearby & Search Schemas
# -----------------------------

class ServiceNearbyResponse(BaseModel):
    service_id: UUID
    service_name: str
    price: int
    duration: int
    description: Optional[str] = None
    service_image_path: Optional[str] = None
    category_name: Optional[str] = None

    class Config:
        from_attributes = True

class ServiceProviderNearbyResponse(BaseModel):
    sp_id: UUID
    name: Optional[str] = None
    experience: Optional[int] = None
    profile_image_path: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_image_path: Optional[str] = None
    speciality: Optional[str] = None
    status: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    distance_km: float
    average_rating: float = 0.0
    total_reviews: int = 0
    services: List[ServiceNearbyResponse] = []
    categories: List[str] = []

    class Config:
        from_attributes = True

# Mini Response Schema (Legacy/Simple List)
class ServiceProviderMiniResponse(BaseModel):
    sp_id: UUID
    name: Optional[str] = None
    speciality: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    profile_image_path: Optional[str] = None
    average_rating: float = 0.0
    total_reviews: int = 0

    class Config:
        from_attributes = True

# -----------------------------
# Admin: SP List & Details
# -----------------------------
class AdminSPDetails(BaseModel):
    """Aggregated Service Provider info for admin dashboard"""
    # User Info (from UsersRegistration)
    user_id: UUID
    name: Optional[str] = None
    email: str
    mobile: Optional[str] = None
    role: str
    city: Optional[str] = None
    profile_image_path: Optional[str] = None
    is_verified: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    # SP specific info (from ServiceProvider)
    sp_status: str = "pending" # pending, approved, declined, blocked
    clinic_name: Optional[str] = None
    speciality: Optional[str] = None
    location: Optional[str] = None
    has_fcm_token: bool = False
    average_rating: float = 0.0
    total_reviews: int = 0
    
    # Counts
    total_services: int = 0
    total_appointments: int = 0
    
    class Config:
        from_attributes = True

class AdminSPFullDetails(AdminSPDetails):
    """Deep detail view for a specific SP"""
    fcm_token: Optional[str] = Field(None, description="Full FCM token for debugging")
    description: Optional[str] = None
    experience: Optional[int] = None
    clinic_image_path: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    
    # Nested detail lists
    # services: List[ServiceResponse] # Need to import or define if needed
    # appointments: List[AppointmentResponse]
    
    class Config:
        from_attributes = True

class AdminSPListResponse(BaseModel):
    """Paginated admin response for service providers"""
    total_count: int
    page: int
    page_size: int
    total_pages: int
    providers: List[AdminSPDetails]
    
    # Summary stats
    total_pending: int = 0
    total_approved: int = 0
    total_declined: int = 0
    total_blocked: int = 0
    total_active_users: int = 0
    
    class Config:
        from_attributes = True
