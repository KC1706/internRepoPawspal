from pydantic import BaseModel, ConfigDict, HttpUrl
from datetime import datetime
from typing import List, Optional
from uuid import UUID

class SliderBase(BaseModel):
    click_url: Optional[str] = None
    title: Optional[str] = None
    order: int = 0
    is_active: bool = True

class SliderCreate(SliderBase):
    pass

class SliderUpdate(SliderBase):
    click_url: Optional[str] = None
    title: Optional[str] = None
    order: Optional[int] = None
    is_active: Optional[bool] = None

class SliderRead(SliderBase):
    id: UUID
    image_key: str
    public_url: str # CloudFront URL
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
