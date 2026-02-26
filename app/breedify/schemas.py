from pydantic import BaseModel, Field, ConfigDict, computed_field
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from app.config.settings import settings
import os

class LocationPoint(BaseModel):
    # longitude first, then latitude (WGS84)
    lon: float = Field(..., ge=-180, le=180)
    lat: float = Field(..., ge=-90, le=90)

class BreedingListCreate(BaseModel):
    pet_id: UUID
    notes: Optional[str] = None
    preferred_breeds: Optional[List[str]] = None
    vaccination_status: bool = False
    # Removed confusing 'distance' field per review
    location: Optional[LocationPoint] = None

class BreedingListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pet_id: UUID
    owner_id: UUID
    notes: Optional[str] = None
    is_active: bool
    preferred_breeds: Optional[List[str]] = None
    vaccination_status: bool
    # Use a unique internal name to avoid shadowing property names during from_attributes lookup
    image_key: Optional[str] = Field(None, alias="image", exclude=True)

    def _generate_url(self) -> Optional[str]:
        """Helper to generate full URL from the stored key"""
        if self.image_key:
            if self.image_key.startswith(("http://", "https://")):
                return self.image_key
            
            # Check for local file
            local_base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "")
            full_local_path = os.path.join(local_base, self.image_key)
            
            if os.path.exists(full_local_path):
                return f"/{self.image_key}".replace("\\", "/")

            return f"{settings.CLOUDFRONT_BASE_URL}/{self.image_key}"
        return None

    @computed_field
    @property
    def image(self) -> Optional[str]:
        return self._generate_url()

    @computed_field
    @property
    def image_path(self) -> Optional[str]:
        """Alias for compatibility"""
        return self._generate_url()

    # Added location field per review
    location: Optional[LocationPoint] = None
    
    created_at: datetime
    updated_at: datetime

    # --- Enriched Data (Joined from PetOwner) ---
    pet_name: Optional[str] = None
    pet_breed: Optional[str] = None
    pet_gender: Optional[str] = None
    pet_image: Optional[str] = None
    pet_age: Optional[dict] = None # {years, months}

class BreedingMatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item: BreedingListOut
    score: int
    distance_km: Optional[float] = None
    reasons: List[str] = []
