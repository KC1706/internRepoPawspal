"""
Lab Technician Schemas
──────────────────────
Pydantic models for lab technician management endpoints.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class LabTechSummary(BaseModel):
    """Compact representation of a lab tech user for listing endpoints."""
    user_id: UUID
    name: Optional[str] = None
    email: str
    mobile: Optional[str] = None
    city: Optional[str] = None
    profile_image_path: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class LabTechListResponse(BaseModel):
    """Paginated response for lab tech listings."""
    total_count: int = Field(..., description="Total number of matching lab technicians")
    page: int = Field(..., ge=1, description="Current page number")
    page_size: int = Field(..., ge=1, description="Items per page")
    total_pages: int = Field(..., ge=1, description="Total number of pages")
    lab_techs: List[LabTechSummary] = Field(default_factory=list, description="List of lab technicians")


class LabTechActionResponse(BaseModel):
    """Response after approving or rejecting a lab tech."""
    message: str
    user_id: UUID
    is_active: bool
