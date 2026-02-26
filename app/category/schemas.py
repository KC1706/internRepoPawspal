from pydantic import BaseModel, HttpUrl, Field, ConfigDict
from typing import Optional
from uuid import UUID
from datetime import datetime

class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=255, description="Unique name of the category")
    description: Optional[str] = Field(None, max_length=500)
    commission_rate: Optional[float] = Field(0.0, ge=0.0, description="Commission percentage (e.g., 10.5)")

class CategoryCreate(CategoryBase):
    image_url: Optional[str] = None

class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    image_url: Optional[str] = None
    commission_rate: Optional[float] = Field(None, ge=0.0)
    is_active: Optional[bool] = None

from app.config.settings import settings
from pydantic import computed_field

class CategoryOut(CategoryBase):
    category_id: UUID
    is_active: bool
    average_rating: float = 0.0
    total_reviews: int = 0
    created_at: datetime
    updated_at: datetime

    image_path: Optional[str] = Field(None, alias="image_url", exclude=True)

    @computed_field
    @property
    def image_url(self) -> Optional[str]:
        """Generate the public CloudFront URL for the category image"""
        if self.image_path:
            # If the path is already a full URL, return it as is
            if self.image_path.startswith(("http://", "https://")):
                return self.image_path
            return f"{settings.CLOUDFRONT_BASE_URL}/{self.image_path}"
        return None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
