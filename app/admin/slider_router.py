from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, delete
from typing import List
from uuid import UUID

from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from app.admin.models import SliderImage
from app.admin.slider_schemas import SliderRead, SliderUpdate
from app.config.settings import settings

router = APIRouter(prefix="/api/sliders", tags=["Slider Management"])

# --- PUBLIC ---

@router.get("/active", response_model=List[SliderRead], summary="Get active sliders for Pet Owners")
def get_active_sliders(db: Session = Depends(get_db)):
    """
    Highly optimized endpoint for retrieving active promotional sliders.
    Used by the Pet Owner mobile app/website home screen.
    """
    try:
        query = select(SliderImage).where(SliderImage.is_active == True).order_by(SliderImage.order.asc())
        sliders = db.execute(query).scalars().all()
        
        results = []
        for s in sliders:
            results.append(SliderRead(
                id=s.id,
                image_key=s.image_key,
                public_url=f"{settings.CLOUDFRONT_BASE_URL}/{s.image_key}",
                click_url=s.click_url,
                title=s.title,
                order=s.order,
                is_active=s.is_active,
                created_at=s.created_at,
                updated_at=s.updated_at
            ))
        return results
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving sliders: {str(e)}"
        )

# --- ADMIN ONLY ---

@router.get("/admin/all", response_model=List[SliderRead], summary="Admin: Generic list of all sliders")
def get_all_sliders(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Retrieve all slider records (including inactive ones) for the admin dashboard.
    """
    try:
        sliders = db.query(SliderImage).order_by(SliderImage.order.asc(), SliderImage.created_at.desc()).all()
        
        results = []
        for s in sliders:
            results.append(SliderRead(
                id=s.id,
                image_key=s.image_key,
                public_url=f"{settings.CLOUDFRONT_BASE_URL}/{s.image_key}",
                click_url=s.click_url,
                title=s.title,
                order=s.order,
                is_active=s.is_active,
                created_at=s.created_at,
                updated_at=s.updated_at
            ))
        return results
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching slider records: {str(e)}"
        )

@router.patch("/{slider_id}", response_model=SliderRead, summary="Admin: Update slider metadata")
async def update_slider(
    slider_id: UUID,
    payload: SliderUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Update the metadata of a slider (title, click_url, order, or active status).
    """
    slider = db.query(SliderImage).filter(SliderImage.id == slider_id).first()
    if not slider:
        raise HTTPException(status_code=404, detail="Slider not found")
    
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(slider, key, value)
    
    try:
        db.commit()
        db.refresh(slider)
        return SliderRead(
            id=slider.id,
            image_key=slider.image_key,
            public_url=f"{settings.CLOUDFRONT_BASE_URL}/{slider.image_key}",
            click_url=slider.click_url,
            title=slider.title,
            order=slider.order,
            is_active=slider.is_active,
            created_at=slider.created_at,
            updated_at=slider.updated_at
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.delete("/{slider_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Admin: Delete a slider")
async def delete_slider(
    slider_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Hard delete a slider record. 
    Note: This does not delete the image from S3, which is standard for safety.
    """
    result = db.execute(delete(SliderImage).where(SliderImage.id == slider_id))
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Slider not found")
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete: {str(e)}")

@router.delete("/admin/batch-delete", status_code=status.HTTP_204_NO_CONTENT, summary="Admin: Batch delete sliders")
async def batch_delete_sliders(
    slider_ids: List[UUID],
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Batch delete multiple sliders at once.
    """
    try:
        db.execute(delete(SliderImage).where(SliderImage.id.in_(slider_ids)))
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Batch delete failed: {str(e)}")
