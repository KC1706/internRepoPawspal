from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID

# Base Service Schema
class ServiceBase(BaseModel):
    service_name: Optional[str] = Field(None, min_length=2, max_length=255, description="Name of the service")
    price: Optional[int] = Field(None, gt=0, le=50000, description="Price in Indian Rupees (₹)")  # Max ₹50,000
    description: Optional[str] = Field(None, max_length=500, description="Detailed description of the service")
    duration: Optional[int] = Field(None, gt=0, le=480, description="Duration in minutes")  # Max 8 hours

# Create Schema (for POST requests)
class ServiceCreate(ServiceBase):
    category_id: UUID
    service_name: str = Field(..., min_length=2, max_length=255)
    price: int = Field(..., gt=0, le=50000, description="Price in Indian Rupees (₹)")
    duration: int = Field(..., gt=0, le=480, description="Duration in minutes")

# Update Schema (for PUT requests, all fields optional)
class ServiceUpdate(ServiceBase):
    category_id: Optional[UUID] = None

# Response Schema (for API responses)
class ServiceResponse(BaseModel):
    service_id: UUID
    service_provider_id: UUID
    category_id: Optional[UUID] = None
    service_name: str
    price: int  # Price in Indian Rupees (₹)
    description: Optional[str] = None
    duration: int

    class Config:
        from_attributes = True  # Allows conversion from SQLAlchemy models

# Mini Response Schema (for lists, with essential fields)
class ServiceMiniResponse(BaseModel):
    service_id: UUID
    service_name: str
    price: int  # Price in Indian Rupees (₹)
    description: Optional[str] = None
    duration: int
    category_id: Optional[UUID] = None

    class Config:
        from_attributes = True
