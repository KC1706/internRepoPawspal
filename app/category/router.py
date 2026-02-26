from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from . import schemas, crud
from app.service_providers.schemas import ServiceProviderResponse
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
from app.config.settings import settings
import requests
import logging

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/category",
    tags=["Category"],
    responses={404: {"description": "Not found"}},
)

async def _upload_image_to_s3(file: UploadFile, category_id: str):
    """Helper function to upload image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.CATEGORY_IMAGE]
        file_content = await file.read()
        file_size = len(file_content)
        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'.")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if file_size > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(category_id), entity_id=str(category_id), mime_type=mime_type)
        service = S3_Upload_Service()
        presigned = service.create_presigned_post(
            object_key=object_key, 
            mime_type=mime_type, 
            max_size_mb=rules["max_size_mb"]
        )
        
        # Upload
        from io import BytesIO
        files = {"file": (file.filename, BytesIO(file_content), mime_type)}
        data = {k: v for k, v in presigned["fields"].items()}
        
        resp = requests.post(presigned["url"], files=files, data=data, timeout=30)
        if resp.status_code not in [200, 204]:
             raise Exception(f"S3 upload failed: {resp.status_code} {resp.text}")
             
        return object_key
    except Exception as e:
        logger.error(f"S3 Upload Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# --- Read Endpoints (Auth: Admin, SP, PO) ---
@router.get("/", response_model=List[schemas.CategoryOut], status_code=status.HTTP_200_OK)
def read_categories(
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin", "service_provider", "pet_owner"))
):
    """
    Retrieve all categories.
    """
    return crud.get_categories(db)

@router.get("/{category_id}", response_model=schemas.CategoryOut, status_code=status.HTTP_200_OK)
def read_category(
    category_id: UUID, 
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin", "service_provider", "pet_owner"))
):
    """
    Retrieve a specific category by ID.
    """
    category = crud.get_category(db, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Category with id {category_id} not found."
        )
    return category
    
# --- Public Endpoints ---

@router.get("/public/list", response_model=List[schemas.CategoryOut], status_code=status.HTTP_200_OK)
def read_categories_public(db: Session = Depends(get_db)):
    """
    🌍 **Public Feed**: Retrieve all service categories.
    - **High Performance**: Returns denormalized `average_rating` and `total_reviews` in O(1).
    - **Usage**: Use this for the main home screen category grid.
    """
    return crud.get_categories(db)

@router.get("/{category_id}/providers", response_model=List[ServiceProviderResponse], status_code=status.HTTP_200_OK)
def read_category_providers(
    category_id: UUID, 
    db: Session = Depends(get_db)
):
    """
    🔍 **Provider Search**: Retrieve all approved service providers in a specific category.
    - **Real-time Data**: Returns providers with their latest `average_rating` and `total_reviews`.
    - **Speed**: Optimized SQL join ensures fastest response times even with large datasets.
    """
    return crud.get_providers_by_category(db, category_id)

# --- Write Endpoints (Auth: Admin Only) ---

@router.post("/", response_model=schemas.CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    name: str = Form(..., min_length=2, max_length=255),
    description: Optional[str] = Form(None, max_length=500),
    commission_rate: Optional[float] = Form(0.0),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Create a new category with seamless image upload. **Admin Only**.
    """
    try:
        category_data = {
            "name": name,
            "description": description,
            "commission_rate": commission_rate
        }
        category_create = schemas.CategoryCreate(**category_data)
        category = crud.create_category(db, category_create)
        
        if image:
            key = await _upload_image_to_s3(image, str(category.category_id))
            category.image_url = key
            db.commit()
            db.refresh(category)
            
        return category
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/{category_id}", response_model=schemas.CategoryOut, status_code=status.HTTP_200_OK)
async def update_category(
    category_id: UUID, 
    name: Optional[str] = Form(None, min_length=2, max_length=255),
    description: Optional[str] = Form(None, max_length=500),
    commission_rate: Optional[float] = Form(None),
    is_active: Optional[bool] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Update a category with seamless image upload. **Admin Only**.
    """
    try:
        current_category = crud.get_category(db, category_id)
        if not current_category:
            raise HTTPException(status_code=404, detail="Category not found")

        update_data = {}
        if name is not None: update_data["name"] = name
        if description is not None: update_data["description"] = description
        if commission_rate is not None: update_data["commission_rate"] = commission_rate
        if is_active is not None: update_data["is_active"] = is_active
        
        if update_data:
            category_update = schemas.CategoryUpdate(**update_data)
            crud.update_category(db, category_id, category_update)
            
        if image:
            key = await _upload_image_to_s3(image, str(category_id))
            current_category.image_url = key
            db.commit()
            
        db.refresh(current_category)
        return current_category
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: UUID, 
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Delete a category. **Admin Only**.
    """
    crud.delete_category(db, category_id)
    return None
