
from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime

class LocationBase(BaseModel):
    country: str = Field(..., max_length=100)
    state: str = Field(..., max_length=100)
    city: str = Field(..., max_length=255)
    area: str = Field(..., max_length=255)

class LocationCreate(LocationBase):
    pass

class LocationUpdate(BaseModel):
    country: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=255)
    area: Optional[str] = Field(None, max_length=255)

class Location(LocationBase):
    id: UUID
    updated_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True