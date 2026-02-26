import uuid
import os
from pydantic import BaseModel, field_serializer, computed_field, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime
from app.config.settings import settings


class ModerationAction(BaseModel):
    """
    Schema for admin moderation actions on tips.
    
    action: The moderation action to perform
        - approve_creation: Approve a newly created tip (publishes it)
        - approve_update: Apply pending update changes
        - reject_update: Discard pending update changes
        - approve_delete: Confirm and delete the tip
        - reject_delete: Cancel the deletion request
    reason: Optional reason for the action (useful for rejections)
    """
    action: Literal[
        "approve_creation",
        "approve_update", 
        "reject_update",
        "approve_delete",
        "reject_delete",
        "approve",
        "reject",
        "delete"
    ]
    reason: Optional[str] = None

class TipBase(BaseModel):
    name: str
    title: str
    description: str

class TipCreate(TipBase):
    pass

class TipUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None

class TipOut(TipBase):
    id: uuid.UUID

    image_url: Optional[str] = None
    creator_role: str
    creator_name: str
    is_published: bool = False
    published_at: Optional[datetime] = None
    pending_update: Optional[dict] = None
    pending_delete: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
    
    @field_serializer('created_at', 'updated_at')
    def serialize_datetime(self, dt: Optional[datetime], _info):
        return dt.isoformat() if dt else None