from pydantic import BaseModel, ConfigDict, Field, computed_field
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from app.common_enums import Species
from app.config.settings import settings
import os

class AdoptionBase(BaseModel):
    name: str
    species: Species
    breed: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    color: Optional[str] = None
    weight: Optional[float] = None
    
    # fee removed
    reason: Optional[str] = None
    vaccinated: bool = False
    neutered: bool = False
    
    contact_number: Optional[str] = None
    city: Optional[str] = None

class AdoptionCreate(AdoptionBase):
    pass

class AdoptionUpdate(AdoptionBase):
    name: Optional[str] = None
    species: Optional[Species] = None
    is_active: Optional[bool] = None

class AdoptionResponse(AdoptionBase):
    id: UUID
    owner_id: Optional[UUID]
    # Use a unique internal name to avoid shadowing property names during from_attributes lookup
    image_key: Optional[str] = Field(None, alias="image_path", exclude=True)
    is_active: bool
    # created_at: Optional[datetime] = None 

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
    def image_path(self) -> Optional[str]:
        return self._generate_url()

    @computed_field
    @property
    def image(self) -> Optional[str]:
        """Alias for frontend compatibility"""
        return self._generate_url()

    model_config = ConfigDict(from_attributes=True)

class AdoptionMiniResponse(BaseModel):
    id: UUID
    name: str
    species: Species
    breed: Optional[str]
    # Use unique internal name
    image_key: Optional[str] = Field(None, alias="image_path", exclude=True)
    # fee removed
    city: Optional[str]
    
    def _generate_url(self) -> Optional[str]:
        if self.image_key:
            if self.image_key.startswith(("http://", "https://")):
                return self.image_key
            local_base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "")
            full_local_path = os.path.join(local_base, self.image_key)
            if os.path.exists(full_local_path):
                return f"/{self.image_key}".replace("\\", "/")
            return f"{settings.CLOUDFRONT_BASE_URL}/{self.image_key}"
        return None

    @computed_field
    @property
    def image_path(self) -> Optional[str]:
        return self._generate_url()

    @computed_field
    @property
    def image(self) -> Optional[str]:
        return self._generate_url()

    model_config = ConfigDict(from_attributes=True)

class AdoptionInquiry(BaseModel):
    inquirer_name: str
    message: str
    contact_info: Optional[str] = None
