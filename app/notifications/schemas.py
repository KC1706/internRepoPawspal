from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID

class NotificationBase(BaseModel):
    title: str
    body: str
    data: Optional[Dict[str, Any]] = None
    is_read: Optional[bool] = False

class NotificationOut(NotificationBase):
    id: UUID
    created_at: datetime
    user_id: UUID

    class Config:
        from_attributes = True

class NotificationUpdate(BaseModel):
    is_read: bool = True

class UnreadCountResponse(BaseModel):
    count: int


class NotificationBroadcast(BaseModel):
    title: str
    body: str
    image_url: Optional[str] = None
    target_audience: str  # "all", "pet_owner", "service_provider", "specific"
    user_ids: Optional[list[str]] = None  # Required if target_audience is "specific"
