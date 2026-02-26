from pydantic import BaseModel, computed_field, field_validator
from typing import Optional
from uuid import UUID
from app.teams.models import SectionEnum
from app.config.settings import settings

class TeamBase(BaseModel):
    name: str
    position: str
    section: SectionEnum
    linkedin_url: Optional[str] = None
    image_path: Optional[str] = None

    @field_validator('section', mode='before')
    @classmethod
    def normalize_section(cls, v):
        if isinstance(v, str):
             # Replace underscores with spaces to handle inputs like "Board_of_Directors"
            return v.replace('_', ' ')
        return v

class TeamCreate(TeamBase):
    pass

class TeamUpdate(BaseModel):
    # PATCH-style update: only provided fields are updated
    name: Optional[str] = None
    position: Optional[str] = None
    section: Optional[SectionEnum] = None
    linkedin_url: Optional[str] = None
    image_path: Optional[str] = None
    
    @field_validator('section', mode='before')
    @classmethod
    def normalize_section(cls, v):
        if isinstance(v, str):
            return v.replace('_', ' ')
        return v
    
class TeamResponse(TeamBase):
    id: UUID
    
    @computed_field
    @property
    def public_image_url(self) -> Optional[str]:
        """Generate the public CloudFront URL for the team member's image"""
        if self.image_path:
            return f"{settings.CLOUDFRONT_BASE_URL}/{self.image_path}"
        return None

    class Config:
        from_attributes = True
        
