from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List

from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from app.adoption.models import Adoption
from .admin_stats_schemas import AdoptionStatsResponse, AdoptionStatsSummary, SpeciesBreakdown, BreedBreakdown, RecentListingItem

router = APIRouter(prefix="/api/admin/statistics/adoption", tags=["Admin Statistics"])

@router.get("", response_model=AdoptionStatsResponse, summary="Get Adoption Statistics")
def get_adoption_statistics(
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Retrieves comprehensive statistics for pet adoptions.
    
    Includes:
    - Summary (Total, Active, Vaccinated, Neutered)
    - Species Breakdown
    - Top Breeds
    - 5 Most Recent Listings
    """
    try:
        # 1. Summary Metrics
        total_listings = db.query(func.count(Adoption.id)).scalar() or 0
        active_listings = db.query(func.count(Adoption.id)).filter(Adoption.is_active == True).scalar() or 0
        vaccinated_count = db.query(func.count(Adoption.id)).filter(Adoption.vaccinated == True).scalar() or 0
        neutered_count = db.query(func.count(Adoption.id)).filter(Adoption.neutered == True).scalar() or 0
        
        summary = AdoptionStatsSummary(
            total_listings=total_listings,
            active_listings=active_listings,
            vaccinated_count=vaccinated_count,
            neutered_count=neutered_count
        )
        
        # 2. Species Breakdown
        species_results = db.query(
            Adoption.species,
            func.count(Adoption.id).label("count")
        ).group_by(Adoption.species).all()
        
        species_breakdown = [
            SpeciesBreakdown(species=row.species.value if hasattr(row.species, 'value') else str(row.species), count=row.count)
            for row in species_results
        ]
        
        # 3. Top Breeds Breakdown (Top 10)
        breed_results = db.query(
            Adoption.breed,
            func.count(Adoption.id).label("count")
        ).filter(Adoption.breed != None).group_by(Adoption.breed).order_by(func.count(Adoption.id).desc()).limit(10).all()
        
        top_breeds = [
            BreedBreakdown(breed=row.breed, count=row.count)
            for row in breed_results
        ]
        
        # 4. Recent Listings (Top 5)
        # Handle created_at which is a String(50) in the model (ISO format)
        recent_listings_query = db.query(Adoption).order_by(Adoption.created_at.desc()).limit(5).all()
        
        recent_listings = [
            RecentListingItem(
                id=str(item.id),
                name=item.name,
                breed=item.breed,
                created_at=item.created_at
            ) for item in recent_listings_query
        ]
        
        return AdoptionStatsResponse(
            summary=summary,
            species_breakdown=species_breakdown,
            top_breeds=top_breeds,
            recent_listings=recent_listings
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving adoption statistics: {str(e)}"
        )
