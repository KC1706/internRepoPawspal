"""
SP Lab Test Schemas
───────────────────
Pydantic models for laboratory test management and pricing.
"""

from __future__ import annotations
from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime


class LabTestBase(BaseModel):
    name: str = Field(..., example="Complete Blood Count", description="Full name of the laboratory test")
    code: Optional[str] = Field(None, example="CBC", description="Short identifier or medical code for the test")
    description: Optional[str] = Field(None, description="Detailed explanation of what the test measures and why it's performed")
    category: Optional[str] = Field(None, example="Hematology", description="Medical category/specialty the test belongs to")


class LabTestCreate(LabTestBase):
    """Payload to create a new lab test. SPs can create custom tests."""
    price: Optional[float] = Field(None, ge=0, description="Initial price the SP charges for this custom test")


class LabTestResponse(LabTestBase):
    """Full representation of a lab test."""
    id: UUID
    is_base: bool = Field(..., description="True if this is a system-wide standard test")
    created_by_id: Optional[UUID] = Field(None, description="The user ID of the SP who created this custom test, or null if system-base")
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LabTestPriceUpdate(BaseModel):
    """Payload for an SP to set or update the price of a specific lab test."""
    lab_test_id: UUID = Field(..., description="The UUID of the lab test to price")
    price: float = Field(..., ge=0, description="The custom price the SP charges for this test")


class LabTestPriceResponse(BaseModel):
    """Representation of an SP's custom price for a test."""
    lab_test_id: UUID
    test_name: Optional[str] = None
    price: float
    updated_at: datetime

    class Config:
        from_attributes = True


class LabOrderItemResponse(BaseModel):
    """Details of a single test item within a lab order."""
    id: UUID
    lab_test_id: UUID
    test_name: Optional[str] = None
    test_code: Optional[str] = None
    price_at_order: float = Field(..., description="The price captured at the moment the order was placed")

    @model_validator(mode="before")
    @classmethod
    def populate_test_info(cls, data: Any) -> Any:
        # If it's a model instance (from_attributes=True)
        if hasattr(data, "test") and data.test:
            setattr(data, "test_name", data.test.name)
            setattr(data, "test_code", data.test.code)
        # If it's a dict (before validation)
        elif isinstance(data, dict) and "test" in data and data["test"]:
            test = data["test"]
            data["test_name"] = test.name if hasattr(test, "name") else test.get("name")
            data["test_code"] = test.code if hasattr(test, "code") else test.get("code")
        return data

    class Config:
        from_attributes = True


class LabTestDetailsResponse(LabTestResponse):
    """Extended response including the SP's specific price if requested."""
    price: Optional[float] = Field(None, description="The price charged by the requesting SP for this test")
