"""
EMR Pydantic Schemas
────────────────────
Request / response models for the EMR API endpoints.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime
from app.sp_labtest.schemas import LabOrderItemResponse


# ─── Enums (mirrored from models for Swagger) ───

class VisitStatusEnum(str):
    scheduled = "scheduled"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class LabTechnicianResponse(BaseModel):
    """A lab technician available for assignment to a lab order."""
    user_id: UUID = Field(..., description="Unique identifier of the lab technician")
    name: Optional[str] = Field(None, description="Full name of the lab technician")
    email: str = Field(..., description="Email address")
    profile_image_path: Optional[str] = Field(None, description="Profile image URL")
    is_active: bool = Field(..., description="Whether the lab technician account is currently active")

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────
# Visit Schemas
# ─────────────────────────────────────────────────

class VisitCreate(BaseModel):
    """Create a new veterinary visit with optional SOAP notes."""
    pet_id: UUID = Field(..., description="UUID of the pet being examined")
    owner_id: UUID = Field(..., description="UUID of the pet owner")

    subjective: Optional[str] = Field(None, description="Owner's complaint / history (S)")
    objective: Optional[str] = Field(None, description="Exam findings, vitals (O)")
    assessment: Optional[str] = Field(None, description="Diagnosis (A)")
    plan: Optional[str] = Field(None, description="Treatment plan (P)")

    weight_kg: Optional[float] = Field(None, ge=0, description="Pet weight in kg")
    temperature_c: Optional[float] = Field(None, ge=30, le=45, description="Body temperature °C")
    heart_rate: Optional[int] = Field(None, ge=0, description="Heart rate bpm")
    respiratory_rate: Optional[int] = Field(None, ge=0, description="Respiratory rate bpm")
    notes: Optional[str] = Field(None, description="Additional notes")
    assigned_lab_tech_id: Optional[UUID] = Field(
        None,
        description="UUID of the lab technician to assign this visit to. "
                    "Get available technicians from `GET /emr/lab-technicians`."
    )


class VisitUpdate(BaseModel):
    """Update an existing visit (partial update)."""
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None

    weight_kg: Optional[float] = Field(None, ge=0)
    temperature_c: Optional[float] = Field(None, ge=30, le=45)
    heart_rate: Optional[int] = Field(None, ge=0)
    respiratory_rate: Optional[int] = Field(None, ge=0)
    notes: Optional[str] = None
    status: Optional[str] = Field(None, description="Visit status: scheduled, in_progress, completed, cancelled")
    assigned_lab_tech_id: Optional[UUID] = None


class VisitResponse(BaseModel):
    """Full visit representation returned from the API."""
    id: UUID
    pet_id: UUID
    vet_id: UUID
    owner_id: UUID
    assigned_lab_tech_id: Optional[UUID] = None
    assigned_lab_tech_name: Optional[str] = None
    visit_date: datetime
    status: str

    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None

    weight_kg: Optional[float] = None
    temperature_c: Optional[float] = None
    heart_rate: Optional[int] = None
    respiratory_rate: Optional[int] = None
    notes: Optional[str] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VisitListResponse(BaseModel):
    """Paginated list of visits."""
    total_count: int
    page: int
    page_size: int
    total_pages: int
    visits: List[VisitResponse] = []


# ─────────────────────────────────────────────────
# Clinical Context (SOAP/Vitals) for Lab Techs
# ─────────────────────────────────────────────────

class VisitVitals(BaseModel):
    weight_kg: Optional[float] = None
    temperature_c: Optional[float] = None
    heart_rate: Optional[int] = None
    respiratory_rate: Optional[int] = None

class VisitSOAP(BaseModel):
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None

# ─────────────────────────────────────────────────
# Lab Order Schemas
# ─────────────────────────────────────────────────

class LabOrderCreate(BaseModel):
    """Create a new lab order for a visit."""
    visit_id: UUID = Field(..., description="UUID of the associated visit")
    pet_id: UUID = Field(..., description="UUID of the pet")
    panel_name: str = Field(..., min_length=1, max_length=200, description="Lab panel name, e.g. CBC, Metabolic Panel")
    panel_code: Optional[str] = Field(None, max_length=50, description="Panel code, e.g. CBC, BMP")
    priority: str = Field("routine", description="Priority: routine, urgent, stat")
    notes: Optional[str] = Field(None, description="Additional instructions for the lab")
    test_ids: List[UUID] = Field(default_factory=list, description="List of LabTest UUIDs to include in this order")
    assigned_lab_tech_id: Optional[UUID] = Field(
        None,
        description="UUID of the lab technician to assign this order to. "
                    "Get available technicians from `GET /emr/lab-technicians`."
    )


class LabOrderUpdate(BaseModel):
    """Update lab order (status, notes)."""
    status: Optional[str] = Field(None, description="Order status: pending, sample_collected, in_lab, completed, cancelled")
    notes: Optional[str] = None
    assigned_lab_tech_id: Optional[UUID] = None


class LabOrderResponse(BaseModel):
    """Full lab order representation."""
    id: UUID
    visit_id: UUID
    pet_id: UUID
    ordered_by: UUID
    assigned_lab_tech_id: Optional[UUID] = None
    assigned_lab_tech_name: Optional[str] = None
    panel_name: str
    panel_code: Optional[str] = None
    priority: str
    status: str
    notes: Optional[str] = None
    test_items: List[LabOrderItemResponse] = []
    
    # Clinical Context for Technicians
    visit_vitals: Optional[VisitVitals] = None
    visit_soap: Optional[VisitSOAP] = None
    
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LabOrderListResponse(BaseModel):
    """Paginated list of lab orders."""
    total_count: int
    page: int
    page_size: int
    total_pages: int
    orders: List[LabOrderResponse] = []


# ─────────────────────────────────────────────────
# Lab Result Schemas
# ─────────────────────────────────────────────────

class LabResultItemCreate(BaseModel):
    """Individual analyte within a lab result."""
    analyte_name: str = Field(..., min_length=1, max_length=100, description="e.g. WBC, RBC, Glucose")
    value: float = Field(..., description="Measured value")
    unit: str = Field(..., min_length=1, max_length=30, description="e.g. x10^3/µL, mg/dL")
    reference_low: Optional[float] = Field(None, description="Lower reference range")
    reference_high: Optional[float] = Field(None, description="Upper reference range")
    flag: str = Field("normal", description="Result flag: normal, low, high, critical")


class LabResultCreate(BaseModel):
    """Submit lab results for an order."""
    order_id: UUID = Field(..., description="UUID of the lab order")
    report_pdf_url: Optional[str] = Field(None, description="S3 URL for the PDF report")
    summary: Optional[str] = Field(None, description="Text summary of the results")
    items: List[LabResultItemCreate] = Field(default_factory=list, description="Individual analyte results")


class LabResultItemResponse(BaseModel):
    """Individual analyte result in the response."""
    id: UUID
    analyte_name: str
    value: float
    unit: str
    reference_low: Optional[float] = None
    reference_high: Optional[float] = None
    flag: str

    class Config:
        from_attributes = True


class LabResultResponse(BaseModel):
    """Full lab result representation."""
    id: UUID
    order_id: UUID
    submitted_by: UUID
    report_pdf_url: Optional[str] = None
    summary: Optional[str] = None
    created_at: datetime
    items: List[LabResultItemResponse] = []
    panel_name: Optional[str] = None
    status: Optional[str] = None
    submitted_by_name: Optional[str] = None
    ordered_by_name: Optional[str] = None

    class Config:
        from_attributes = True


class PetLabsResponse(BaseModel):
    """All lab results for a pet (paginated)."""
    total_count: int
    page: int
    page_size: int
    total_pages: int
    results: List[LabResultResponse] = []
