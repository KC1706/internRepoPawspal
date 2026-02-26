from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import List

class StatsSummary(BaseModel):
    """How the summary cards will be populated."""
    total_revenue: float
    total_provider_earnings: float
    total_services_offered: int
    total_categories_offered: int
    
    model_config = ConfigDict(from_attributes=True)

class StatsBreakdownItem(BaseModel):
    """Row item for the revenue breakdown table."""
    service_provider: str
    service_name: str
    category_name: str | None = None
    amount: float
    our_revenue: float
    date: datetime

    model_config = ConfigDict(from_attributes=True)

class CategoryStats(BaseModel):
    category_name: str
    total_revenue: float
    total_services_count: int

    model_config = ConfigDict(from_attributes=True)

class StatsResponse(BaseModel):
    """Main response model for the statistics endpoint."""
    summary: StatsSummary
    category_breakdown: List[CategoryStats] = []
    breakdown: List[StatsBreakdownItem]

    model_config = ConfigDict(from_attributes=True)
