from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from typing import List, Optional
from uuid import UUID
from concurrent.futures import ThreadPoolExecutor

from app.adoption.models import Adoption
from app.adoption.schemas import AdoptionCreate, AdoptionUpdate
# from app.utils.s3.s3_client import check_s3_file_exists # Removed unused import
from app.authentication.models import UsersRegistration
from app.service_providers.models import ServiceProvider

def create_adoption_post(db: Session, adoption: AdoptionCreate, owner_id: UUID, image_path: Optional[str] = None) -> Adoption:
    db_adoption = Adoption(
        **adoption.model_dump(),
        owner_id=owner_id,
        image_path=image_path
    )
    db.add(db_adoption)
    db.commit()
    db.refresh(db_adoption)
    return db_adoption

def get_adoption_posts(
    db: Session, 
    skip: int = 0, 
    limit: int = 100,
    species: Optional[str] = None,
    breed: Optional[str] = None,
    search: Optional[str] = None
) -> List[Adoption]:
    query = db.query(Adoption).filter(Adoption.is_active == True)
    
    # O(1) Indexed Lookups for strict dropdown selections
    if species and species.lower() != 'all':
        query = query.filter(Adoption.species == species)
        
    if breed and breed.lower() != 'all':
        query = query.filter(Adoption.breed == breed)
        
    # Free-text search fallback (indexed if trigram index is set up, otherwise sequential)
    if search:
        query = query.filter(
            (Adoption.name.ilike(f"%{search}%")) | 
            (Adoption.breed.ilike(f"%{search}%"))
        )
        
    return query.offset(skip).limit(limit).all()

def get_adoption_post_by_id(db: Session, adoption_id: UUID) -> Optional[Adoption]:
    return db.query(Adoption).filter(Adoption.id == adoption_id).first()

def delete_adoption_post(db: Session, adoption_id: UUID, user_id: UUID, role: str) -> bool:
    """
    Deletes an adoption post.
    - Admin/Superadmin can delete any post.
    - SP can delete only their own posts.
    """
    post = db.query(Adoption).filter(Adoption.id == adoption_id).first()
    if not post:
        return False # Not found

    if role in ["admin", "superadmin"]:
        # Admin can delete anything
        pass
    else:
        # Check ownership
        if post.owner_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this post."
            )
    
    db.delete(post)
    db.commit()
    return True

def get_adoptable_pets_by_owner(db: Session, owner_id: UUID) -> List[Adoption]:
    return db.query(Adoption).filter(Adoption.owner_id == owner_id).all()
