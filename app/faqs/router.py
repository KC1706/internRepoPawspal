from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from uuid import UUID
from app.config.database import get_db
from app.core.dependencies import require_role
from . import schemas, crud, models

router = APIRouter(tags=["FAQ"])

# ============ PUBLIC ENDPOINT ============

@router.get("/api/faq", response_model=Dict[str, List[schemas.FAQOut]])
def get_all_faqs(db: Session = Depends(get_db)):
    """
    Public endpoint - No authentication required
    Fetches all Frequently Asked Questions to be displayed on the landing page.
    """
    faqs = crud.get_faqs(db)
    return {
        "data": [schemas.FAQOut.model_validate(faq) for faq in faqs]
    }

# ============ ADMIN ENDPOINTS ============

@router.post("/api/admin/faq", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_faq(
    faq_data: schemas.FAQCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Admin only endpoint - Requires Bearer Token
    Admin creates a new FAQ entry with a question and answer.
    """
    new_faq = crud.create_faq(db, faq_data)
    return {
        "message": "FAQ created successfully",
        "id": new_faq.id
    }

@router.put("/api/admin/faq/{id}", response_model=Dict[str, str])
def update_faq(
    id: UUID,
    faq_data: schemas.FAQUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Admin only endpoint - Requires Bearer Token
    Allows an admin to edit an existing FAQ.
    """
    db_faq = crud.get_faq(db, id)
    if not db_faq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FAQ with id {id} not found"
        )
    
    crud.update_faq(db, db_faq, faq_data)
    return {
        "message": "FAQ updated successfully"
    }

@router.delete("/api/admin/faq/{id}", response_model=Dict[str, str])
def delete_faq(
    id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Admin only endpoint - Requires Bearer Token
    Removes an FAQ entry permanently.
    """
    db_faq = crud.get_faq(db, id)
    if not db_faq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FAQ with id {id} not found"
        )
    
    crud.delete_faq(db, db_faq)
    return {
        "message": "FAQ deleted successfully"
    }