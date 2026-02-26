"""
SP Lab Test Models
──────────────────
Manages laboratory test definitions, service provider custom prices,
and individual test items within a lab order.
"""

import uuid
from sqlalchemy import (
    Column, String, Text, Boolean, Float, ForeignKey, DateTime, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.config.database import Base


class LabTest(Base):
    """
    Registry of all possible lab tests (CBC, BMP, etc.).
    Can be base (system-wide) or custom (added by an SP).
    """
    __tablename__ = "lab_tests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(200), nullable=False)
    code = Column(String(50), nullable=True)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    
    # is_base=True means it's a "common" test from the backend
    is_base = Column(Boolean, default=False, nullable=False, index=True)
    
    # Who created it (None for system-wide base tests)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=True, index=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    sp_prices = relationship("ServiceProviderLabTest", back_populates="test")
    order_items = relationship("LabOrderItem", back_populates="test")


class ServiceProviderLabTest(Base):
    """
    Links a LabTest to a Service Provider with a specific price.
    """
    __tablename__ = "sp_lab_test_prices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sp_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=False, index=True)
    lab_test_id = Column(UUID(as_uuid=True), ForeignKey("lab_tests.id"), nullable=False, index=True)
    
    price = Column(Float, nullable=False, default=0.0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    test = relationship("LabTest", back_populates="sp_prices")

    # Composite index for fast lookup of an SP's price for a specific test
    __table_args__ = (
        Index("idx_sp_lab_test", "sp_id", "lab_test_id", unique=True),
    )


class LabOrderItem(Base):
    """
    Individual test included in a LabOrder. 
    Snapshots the price at the time of ordering.
    """
    __tablename__ = "emr_lab_order_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("emr_lab_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    lab_test_id = Column(UUID(as_uuid=True), ForeignKey("lab_tests.id"), nullable=False, index=True)
    
    price_at_order = Column(Float, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    test = relationship("LabTest", back_populates="order_items")
    # For LabOrder relationship, we'll need to define it in LabOrder model or use a string reference
    # but since LabOrder is in emr, we'll add the backref there.
