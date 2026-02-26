from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import List, Optional
from uuid import UUID
from app.marketplace.models import OrderStatus, MarketplaceCategory

class MarketplaceStatsSummary(BaseModel):
    """🚀 Summary analytics for the marketplace."""
    total_sales: float = Field(..., description="Sum of all completed order totals in USD")
    total_orders: int = Field(..., description="Count of all completed orders")
    avg_order_value: float = Field(..., description="Average value across all completed orders")
    
    model_config = ConfigDict(from_attributes=True)

class MonthlySalesData(BaseModel):
    """📅 Data point for the sales trend graph."""
    month: str = Field(..., description="Month name (e.g., 'Jan', 'Feb')")
    sales: float = Field(..., description="Total sales for this month")

class AdminOrderDetail(BaseModel):
    """📋 Detailed row for the admin orders table."""
    order_id: str = Field(..., description="Human-readable Order ID or UUID")
    customer_name: str = Field(..., description="Full name of the customer")
    service_provider_name: Optional[str] = Field(None, description="Name of the service provider (from first item in order)")
    order_type: Optional[str] = Field(None, description="Primary category of the order (from first item in order)")
    total: float = Field(..., description="Total amount of the order")
    status: OrderStatus = Field(..., description="Current status of the order")
    date: datetime = Field(..., description="Timestamp when the order was created")

    model_config = ConfigDict(from_attributes=True)

class MarketplaceAdminStatsResponse(BaseModel):
    """🏆 Top-level response for Marketplace Admin Analytics."""
    summary: MarketplaceStatsSummary
    monthly_sales: List[MonthlySalesData] = Field(..., description="Trend data for the last 12 months")
    recent_orders: List[AdminOrderDetail] = Field(..., description="List of recent orders with details")

    model_config = ConfigDict(from_attributes=True)
