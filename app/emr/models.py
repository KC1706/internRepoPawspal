"""
EMR Database Models
───────────────────
Electronic Medical Records tables for veterinary visits,
lab orders, and structured lab results.
"""

import uuid
import enum
from sqlalchemy import (
    Column, String, Text, Boolean, Float, Integer,
    DateTime, Date, ForeignKey, Enum as SAEnum, JSON
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.config.database import Base


# ─────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────

class VisitStatus(str, enum.Enum):
    scheduled = "scheduled"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class OrderStatus(str, enum.Enum):
    pending = "pending"
    sample_collected = "sample_collected"
    in_lab = "in_lab"
    completed = "completed"
    cancelled = "cancelled"


class OrderPriority(str, enum.Enum):
    routine = "routine"
    urgent = "urgent"
    stat = "stat"


class ResultFlag(str, enum.Enum):
    normal = "normal"
    low = "low"
    high = "high"
    critical = "critical"


# ─────────────────────────────────────────────────
# Visit (SOAP Notes)
# ─────────────────────────────────────────────────

class Visit(Base):
    __tablename__ = "emr_visits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    pet_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    vet_id = Column(UUID(as_uuid=True), nullable=False, index=True)          # user_id of vet/SP
    owner_id = Column(UUID(as_uuid=True), nullable=False, index=True)        # pet owner
    assigned_lab_tech_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # assigned lab tech

    visit_date = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status = Column(SAEnum(VisitStatus), default=VisitStatus.scheduled, nullable=False, index=True)

    # SOAP notes
    subjective = Column(Text, nullable=True)   # Owner's complaint / history
    objective = Column(Text, nullable=True)     # Exam findings, vitals
    assessment = Column(Text, nullable=True)    # Diagnosis
    plan = Column(Text, nullable=True)          # Treatment plan

    weight_kg = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)
    heart_rate = Column(Integer, nullable=True)
    respiratory_rate = Column(Integer, nullable=True)

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    lab_orders = relationship("LabOrder", back_populates="visit", lazy="selectin")


# ─────────────────────────────────────────────────
# Lab Order
# ─────────────────────────────────────────────────

class LabOrder(Base):
    __tablename__ = "emr_lab_orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    visit_id = Column(UUID(as_uuid=True), ForeignKey("emr_visits.id", ondelete="CASCADE"), nullable=False, index=True)
    pet_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    ordered_by = Column(UUID(as_uuid=True), nullable=False, index=True)      # vet user_id
    assigned_lab_tech_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # assigned lab tech

    panel_name = Column(String(200), nullable=False)       # e.g. "CBC", "Metabolic Panel"
    panel_code = Column(String(50), nullable=True)         # e.g. "CBC", "BMP"
    priority = Column(SAEnum(OrderPriority), default=OrderPriority.routine, nullable=False)
    status = Column(SAEnum(OrderStatus), default=OrderStatus.pending, nullable=False, index=True)

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    visit = relationship("Visit", back_populates="lab_orders")
    results = relationship("LabResult", back_populates="order", lazy="selectin")
    test_items = relationship("LabOrderItem", backref="order", lazy="selectin", cascade="all, delete-orphan")


# ─────────────────────────────────────────────────
# Lab Result (one per order — summary level)
# ─────────────────────────────────────────────────

class LabResult(Base):
    __tablename__ = "emr_lab_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    order_id = Column(UUID(as_uuid=True), ForeignKey("emr_lab_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    submitted_by = Column(UUID(as_uuid=True), nullable=False, index=True)    # lab_tech user_id

    report_pdf_url = Column(String(500), nullable=True)    # S3 signed URL for PDF
    summary = Column(Text, nullable=True)                   # AI/manual summary

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    order = relationship("LabOrder", back_populates="results")
    items = relationship("LabResultItem", back_populates="result", lazy="selectin")


# ─────────────────────────────────────────────────
# Lab Result Item (individual analytes within a result)
# ─────────────────────────────────────────────────

class LabResultItem(Base):
    __tablename__ = "emr_lab_result_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    result_id = Column(UUID(as_uuid=True), ForeignKey("emr_lab_results.id", ondelete="CASCADE"), nullable=False, index=True)

    analyte_name = Column(String(100), nullable=False)     # e.g. "WBC", "RBC", "Glucose"
    value = Column(Float, nullable=False)
    unit = Column(String(30), nullable=False)              # e.g. "x10^3/µL", "mg/dL"
    reference_low = Column(Float, nullable=True)
    reference_high = Column(Float, nullable=True)
    flag = Column(SAEnum(ResultFlag), default=ResultFlag.normal, nullable=False)

    # Relationships
    result = relationship("LabResult", back_populates="items")
