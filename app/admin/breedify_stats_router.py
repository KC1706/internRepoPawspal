from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List

from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from app.breedify.models import BreedingList
from .admin_stats_schemas import BreedifyStatsResponse, BreedifyStatsSummary, BreedBreakdown, RecentListingItem

router = APIRouter(prefix="/api/admin/statistics/breedify", tags=["Admin Statistics"])

@router.get("", response_model=BreedifyStatsResponse, summary="Get Breedify Statistics")
def get_breedify_statistics(
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Retrieves comprehensive statistics for pet breeding listings (Breedify).
    
    Includes:
    - Summary (Total, Active, Vaccinated)
    - Top Preferred Breeds
    - 5 Most Recent Listings
    """
    try:
        # 1. Summary Metrics
        total_listings = db.query(func.count(BreedingList.id)).scalar() or 0
        active_listings = db.query(func.count(BreedingList.id)).filter(BreedingList.is_active == True).scalar() or 0
        vaccinated_count = db.query(func.count(BreedingList.id)).filter(BreedingList.vaccination_status == True).scalar() or 0
        
        summary = BreedifyStatsSummary(
            total_listings=total_listings,
            active_listings=active_listings,
            vaccinated_count=vaccinated_count
        )
        
        # 2. Top Breeds Breakdown (Top 10)
        # In Breedify, the 'breed' isn't directly on BreedingList, it might be on the Pet model.
        # Let's check the BreedingList model again.
        # It has pet_id FK to pet_owner.pet_id.
        # But wait, breeding_list has a relationship 'pet' to 'PetOwner'.
        # Let's check app/pet_owners/models.py
        
        from app.pet_owners.models import PetOwner
        
        breed_results = db.query(
            PetOwner.breed,
            func.count(BreedingList.id).label("count")
        ).join(PetOwner, BreedingList.pet_id == PetOwner.pet_id)\
        .filter(PetOwner.breed != None)\
        .group_by(PetOwner.breed)\
        .order_by(func.count(BreedingList.id).desc())\
        .limit(10).all()
        
        top_breeds = [
            BreedBreakdown(breed=row.breed, count=row.count)
            for row in breed_results
        ]
        
        # 3. Recent Listings (Top 5)
        recent_listings_query = db.query(BreedingList).order_by(BreedingList.created_at.desc()).limit(5).all()
        
        recent_listings = []
        for item in recent_listings_query:
            # We need the breed from the pet relationship or a manual join if lazy loading is disabled
            # The model has: pet = relationship("PetOwner", lazy="raise")
            # So we should join to get the name/breed
            pet = db.query(PetOwner).filter(PetOwner.pet_id == item.pet_id).first()
            recent_listings.append(RecentListingItem(
                id=str(item.id),
                name=pet.name if pet else "Unknown",
                breed=pet.breed if pet else "Unknown",
                created_at=item.created_at
            ))
        
        return BreedifyStatsResponse(
            summary=summary,
            top_breeds=top_breeds,
            recent_listings=recent_listings
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving breedify statistics: {str(e)}"
        )
