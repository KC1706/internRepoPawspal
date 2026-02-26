from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import List, Dict

# --- Shared Schemas ---

class RecentListingItem(BaseModel):
    id: str | None = None
    name: str | None = None
    breed: str | None = None
    created_at: datetime | str | None = None
    model_config = ConfigDict(from_attributes=True)

# --- Adoption Stats ---

class SpeciesBreakdown(BaseModel):
    species: str
    count: int

class BreedBreakdown(BaseModel):
    breed: str
    count: int

class AdoptionStatsSummary(BaseModel):
    total_listings: int
    active_listings: int
    vaccinated_count: int
    neutered_count: int

class AdoptionStatsResponse(BaseModel):
    summary: AdoptionStatsSummary
    species_breakdown: List[SpeciesBreakdown]
    top_breeds: List[BreedBreakdown]
    recent_listings: List[RecentListingItem]
    
    model_config = ConfigDict(from_attributes=True)

# --- Breedify Stats ---

class BreedifyStatsSummary(BaseModel):
    total_listings: int
    active_listings: int
    vaccinated_count: int

class BreedifyStatsResponse(BaseModel):
    summary: BreedifyStatsSummary
    top_breeds: List[BreedBreakdown]
    recent_listings: List[RecentListingItem]
    
    model_config = ConfigDict(from_attributes=True)
