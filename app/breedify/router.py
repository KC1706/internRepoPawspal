from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List, Optional
import json
from pydantic import ValidationError
import requests
import logging

from app.config.database import get_db
from app.core.dependencies import require_role
from app.breedify.schemas import BreedingListCreate, BreedingListOut, BreedingMatchOut
from app.breedify import crud as breedify_crud
from app.pet_owners.models import PetOwner
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/breedify", tags=["Breedify"])

async def _upload_breeding_image(file: UploadFile, breeding_id: UUID) -> str:
    """Helper to upload breeding image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.BREEDIFY_IMAGE]
        file_content = await file.read()
        
        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'. Allowed: {rules['mime_types']}")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if len(file_content) > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(breeding_id), entity_id=str(breeding_id), mime_type=mime_type)
        service = S3_Upload_Service()
        presigned = service.create_presigned_post(
            object_key=object_key, 
            mime_type=mime_type, 
            max_size_mb=rules["max_size_mb"]
        )
        
        from io import BytesIO
        files = {"file": (file.filename, BytesIO(file_content), mime_type)}
        data = {k: v for k, v in presigned["fields"].items()}
        
        resp = requests.post(presigned["url"], files=files, data=data, timeout=30)
        if resp.status_code not in [200, 204]:
             raise Exception(f"S3 upload failed: {resp.status_code} {resp.text}")
             
        return object_key
    except Exception as e:
        logger.error(f"Breedify S3 Upload Error: {e}")
        raise HTTPException(status_code=500, detail=f"Image upload failed: {str(e)}")


@router.get("/my_pets", response_model=List[dict])
async def get_my_breeding_eligible_pets(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner")),
):
    """
    🐶 **Dropdown Source**: Get user's pets for the 'Select Pet' dropdown.
    - Lightweight: Returns ID, Name, Breed, Image.
    - **Fastest Performance**: Optimized for UI selection.
    """
    # Inline query for max speed (no heavy schema validation overhead)
    pets = db.query(PetOwner.pet_id, PetOwner.name, PetOwner.breed, PetOwner.image_path)\
        .filter(PetOwner.owner_id == current_user.user_id).all()
    
    return [
        {
            "id": p.pet_id,
            "name": p.name,
            "breed": p.breed,
            "image": p.image_path 
        } 
        for p in pets
    ]


@router.get("/my_entries", response_model=List[BreedingListOut])
async def get_my_breeding_entries(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner")),
):
    """
    Get all breeding list entries for the current user.
    """
    rows = breedify_crud.list_breeding_entries_by_owner(db, owner_id=current_user.user_id, include_inactive=True)
    return [breedify_crud.to_out_dict(r) for r in rows] # Use CRUD util to dict

@router.get("/admin/all_entries", response_model=List[BreedingListOut])
async def get_all_breeding_entries(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin")),
):
    return breedify_crud.list_all_breeding_entries(db, include_inactive=True)


@router.post("/", response_model=BreedingListOut, status_code=status.HTTP_201_CREATED)
async def create_entry(
    payload: str = Form(..., description="JSON string of BreedingListCreate data"),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner")),
):
    try:
        # Parse JSON payload
        try:
            data_dict = json.loads(payload)
            breeding_data = BreedingListCreate(**data_dict)
        except (json.JSONDecodeError, ValidationError) as e:
            raise HTTPException(status_code=400, detail=f"Invalid payload data: {str(e)}")

        # Check ownership of the pet
        pet = db.query(PetOwner).filter(PetOwner.pet_id == breeding_data.pet_id).first()
        if not pet:
             raise HTTPException(status_code=404, detail="Pet not found")
        if pet.owner_id != current_user.user_id:
             raise HTTPException(status_code=403, detail="You do not own this pet")

        # check if there is any active record available in the breeding list for this pet
        existing = breedify_crud.get_active_breeding_list_by_pet_id(db, pet_id=breeding_data.pet_id)
        if existing:
            raise HTTPException(
                status_code=409,
                detail="An active BreedingList entry for the given pet_id already exists",
            )
        
        owner_id = current_user.user_id
        
        # 1. Create entry generally first to get ID for S3 path
        row = breedify_crud.create_breeding_list(db, owner_id=owner_id, data=breeding_data, image_path=None)
        
        # 2. Upload Image if exists
        if image:
            try:
                key = await _upload_breeding_image(image, row.id)
                row.image = key
                db.commit()
                db.refresh(row)
                
                # Notify Admins
                from app.utils.notifications import notify_admin_new_breeding_entry
                notify_admin_new_breeding_entry(
                    db=db,
                    owner_name=current_user.name if hasattr(current_user, "name") else "A User",
                    pet_name=pet.name,
                    entry_id=row.id
                )
            except Exception as e:
                # Rollback or delete if upload fails
                db.delete(row)
                db.commit()
                raise e

        return breedify_crud.to_out_dict(row)
    except HTTPException:
        raise
    except Exception as e:
        # In prod, log this and return generic error
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{breeding_id}/matches", response_model=List[BreedingMatchOut])
async def get_matches(
    breeding_id: UUID,
    top_n: int = 20,
    max_distance_km: float | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner")),
):
    """
    🔍 **Get Breeding Matches**
    
    Returns a list of compatible pets for breeding.
    
    **Strict Matching Rules:**
    1.  **Same Species**: (e.g., Dog ↔ Dog)
    2.  **Same Breed**: (e.g., Labrador ↔ Labrador)
    3.  **Opposite Gender**: (Male ↔ Female)
    
    **Ranking:**
    -   Matches are ranked by **Score** (Compatibility) and then **Distance**.
    """
    row = breedify_crud.get_breeding_list_by_id(db, breeding_id)
    if not row:
         # Consistent message
        raise HTTPException(status_code=404, detail="No active BreedingList entry found with the given ID")

    # Authorize: only owner can see matches (Strict Privacy)
    if row.owner_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view matches for this breeding entry")

    matches = breedify_crud.list_breeding_matches(
        db,
        top_n=top_n,
        max_distance_km=max_distance_km,
        finder=row,
    )

    return [
        {
            "item": breedify_crud.to_out_dict(m["row"]),
            "score": m["score"],
            "distance_km": m["distance_km"],
            "reasons": m["reasons"],
        }
        for m in matches
    ]

@router.get("/public/feed", response_model=List[BreedingListOut])
def get_public_breeding_feed(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """
    🌍 **Public Feed**: Browse all active breeding profiles.
    - **Performance**: Optimized with SQL Joins (Zero N+1 queries).
    - **Pagination**: Use `skip` and `limit` to scroll through results.
    - **Data**: Includes enriched Pet Details (Name, Image, Breed) directly.
    """
    try:
        return breedify_crud.list_public_breeding_entries(db, skip=skip, limit=limit)
    except Exception as e:
        logger.error(f"Error fetching public feed: {e}")
        raise HTTPException(status_code=500, detail="Unable to retrieve breeding feed")


@router.get("/public/{breeding_id}", response_model=BreedingListOut)
def get_public_breeding_details(
    breeding_id: UUID,
    db: Session = Depends(get_db)
):
    """
    🌍 **Public View**: Get details of a specific breeding profile.
    - Accessible by **Anyone** (Public).
    - Returns details only if the profile is **Active**.
    """
    row = breedify_crud.get_breeding_list_by_id(db, breeding_id)
    if not row or not row.is_active:
         raise HTTPException(status_code=404, detail="Profile not found or not active")
    
    return breedify_crud.to_out_dict(row)

@router.patch("/{breeding_id}/deactivate", response_model=BreedingListOut)
async def deactivate_breeding_entry(
    breeding_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner", "admin")),
):
    row = breedify_crud.get_breeding_list_by_id(db, breeding_id)
    if not row:
        raise HTTPException(status_code=404, detail="No active BreedingList entry found with the given ID")

    # Authorize: Admin or Owner
    is_admin = getattr(current_user, "role", "").lower() in ["admin", "superadmin"]
    if not is_admin and row.owner_id != current_user.user_id:
         raise HTTPException(status_code=403, detail="Not authorized to deactivate this BreedingList entry")

    # Use CRUD function for deactivation
    updated_row = breedify_crud.deactivate_breeding_list(db, breeding_id)
    return breedify_crud.to_out_dict(updated_row)


@router.delete("/{breeding_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_breeding_entry(
    breeding_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("pet_owner", "admin")),
):
    row = breedify_crud.get_breeding_list_by_id(db, breeding_id)
    if not row:
        raise HTTPException(status_code=404, detail="No BreedingList entry found with the given ID")

    # Authorize: Admin or Owner
    is_admin = getattr(current_user, "role", "").lower() in ["admin", "superadmin"]
    if not is_admin and row.owner_id != current_user.user_id:
         raise HTTPException(status_code=403, detail="Not authorized to delete this BreedingList entry")

    breedify_crud.delete_breeding_entry(db, breeding_id)
    return
