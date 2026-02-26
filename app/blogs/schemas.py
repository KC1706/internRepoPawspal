from pydantic import BaseModel, computed_field, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime
from uuid import UUID
from app.config.settings import settings
import os


class ModerationAction(BaseModel):
    """
    Schema for admin moderation actions on blogs.
    
    action: The moderation action to perform
        - approve_creation: Approve a newly created blog (publishes it)
        - approve_update: Apply pending update changes
        - reject_update: Discard pending update changes
        - approve_delete: Confirm and delete the blog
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


class BlogBase(BaseModel):
    name: str
    title: str
    description: str
    


class BlogCreate(BlogBase):
    pass


class BlogUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None


class BlogResponse(BlogBase):
    id: UUID
    image: Optional[str] = None  # Only the S3 object key is stored and returned
    is_published: bool = False
    published_at: Optional[datetime] = None
    pending_update: Optional[dict] = None
    pending_delete: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)