from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import uuid
import json
import logging
import requests
from io import BytesIO
from pydantic import ValidationError

from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from . import schemas, crud
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
from app.config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])

@router.get("/presign-url")
def get_marketplace_presigned_url(
    item_id: UUID,
    mime_type: str = "image/jpeg",
    current_user = Depends(require_role("service_provider"))
):
    """
    **Service Provider Only**: Get a presigned URL to upload an item image directly to S3.
    """
    rules = UPLOAD_RULES[uploadType.MARKETPLACE_IMAGE]
    
    if mime_type not in rules["mime_types"]:
        raise HTTPException(status_code=400, detail=f"Invalid MIME type. Allowed: {rules['mime_types']}")
        
    user_id = current_user["user_id"] if isinstance(current_user, dict) else str(current_user.user_id)
    
    object_key = generate_object_key(
        rules["path"],
        user_id=user_id,
        entity_id=str(item_id),
        mime_type=mime_type
    )
    
    service = S3_Upload_Service()
    presigned = service.create_presigned_post(
        object_key=object_key,
        mime_type=mime_type,
        max_size_mb=rules["max_size_mb"]
    )
    
    return {
        "object_key": object_key,
        "public_url": f"{settings.CLOUDFRONT_BASE_URL}/{object_key}",
        "presigned_payload": presigned,
        "upload_payload": presigned # Alias for compatibility
    }

@router.post("/", response_model=schemas.ItemResponse)
async def create_marketplace_item(
    item_obj: schemas.ItemCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Service Provider Only**: Put an item up for sale.
    """
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ["service_provider", "admin", "superadmin"]:
         raise HTTPException(status_code=403, detail="Only Service Providers and Admins can create marketplace items.")

    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    
    # Validate image_path format if provided
    if item_obj.image_path and not item_obj.image_path.startswith("uploads/"):
        logger.warning(f"Suspect image_path received: {item_obj.image_path}")
    
    new_item = crud.create_item(db, item_obj, user_id, image_path=item_obj.image_path)
    
    item_data = schemas.ItemResponse.model_validate(new_item)
    if new_item.service_provider:
        item_data.sp_name = new_item.service_provider.name
    if new_item.image_path:
        item_data.image_url = f"{settings.CLOUDFRONT_BASE_URL}/{new_item.image_path}"
    
    # Notify Admins and Audit Log
    try:
        from app.utils.notifications import notify_admin_new_marketplace_item
        from app.utils.audit import log_action_task
        
        notify_admin_new_marketplace_item(
            db=db,
            sp_name=new_item.service_provider.name if new_item.service_provider else "A Provider",
            item_name=new_item.name,
            item_id=new_item.id
        )

        background_tasks.add_task(
            log_action_task,
            action="create_marketplace_item",
            entity_type="marketplace_item",
            entity_id=str(new_item.id),
            actor_id=user_id,
            actor_email=current_user.get("email") if isinstance(current_user, dict) else current_user.email,
            actor_role=user_role,
            details={
                "item_name": new_item.name,
                "price": float(new_item.price)
            }
        )

    except Exception as e:
        logger.error(f"Failed to notify/log marketplace item: {e}")

    return item_data

@router.get("/", response_model=List[schemas.ItemResponse])
def list_marketplace_items(
    category: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    **Public**: List all available items for sale.
    """
    items = crud.get_items(db, skip=skip, limit=limit, category=category)
    response = []
    for item in items:
        item_resp = schemas.ItemResponse.model_validate(item)
        if item.service_provider:
            item_resp.sp_name = item.service_provider.name
        if item.image_path:
            item_resp.image_url = f"{settings.CLOUDFRONT_BASE_URL}/{item.image_path}"
        response.append(item_resp)
    return response

@router.get("/{item_id}", response_model=schemas.ItemResponse)
def get_marketplace_item(item_id: UUID, db: Session = Depends(get_db)):
    """
    **Public**: Get details of a specific item.
    """
    item = crud.get_item_by_id(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    item_resp = schemas.ItemResponse.model_validate(item)
    if item.service_provider:
        item_resp.sp_name = item.service_provider.name
    if item.image_path:
        item_resp.image_url = f"{settings.CLOUDFRONT_BASE_URL}/{item.image_path}"
    return item_resp

@router.put("/{item_id}", response_model=schemas.ItemResponse)
def update_marketplace_item(
    item_id: UUID,
    item_update: schemas.ItemUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Owner/Admin**: Update item details.
    """
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    
    db_item = crud.get_item_by_id(db, item_id)
    if not db_item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if user_role not in ["admin", "superadmin"] and db_item.sp_id != user_id:
        raise HTTPException(status_code=403, detail="You do not have permission to update this item")
        
    updated_item = crud.update_item(db, item_id, item_update)
    item_resp = schemas.ItemResponse.model_validate(updated_item)
    if updated_item.service_provider:
        item_resp.sp_name = updated_item.service_provider.name
    if updated_item.image_path:
        item_resp.image_url = f"{settings.CLOUDFRONT_BASE_URL}/{updated_item.image_path}"
    return item_resp

@router.delete("/{item_id}")
def delete_marketplace_item(
    item_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Owner/Admin**: Delete an item.
    """
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    
    # We need to fetch item first to get details for log (before deletion)
    item = crud.get_item_by_id(db, item_id)
    # If permissions fail in CRUD, it returns False, but here we check first or let CRUD handle it.
    # Existing code: `success = crud.delete_item(...)` which checks permissions inside or returns false.
    # Let's rely on CRUD but we want to log WHAT was deleted. 
    # If we delete successfully, we log.
    
    item_name = item.name if item else "Unknown Item"
    item_price = item.price if item else 0.0

    success = crud.delete_item(db, item_id, user_id, user_role)
    if not success:
        raise HTTPException(status_code=404, detail="Item not found or permission denied")
        
    # Audit Log
    from app.utils.audit import log_action_task
    background_tasks.add_task(
        log_action_task,
        action="delete_marketplace_item",
        entity_type="marketplace_item",
        entity_id=str(item_id),
        actor_id=user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else current_user.email,
        actor_role=user_role,
        details={
            "item_name": item_name,
            "price": float(item_price)
        }
    )

    return {"message": "Item deleted successfully"}

@router.get("/sp/my-items", response_model=List[schemas.ItemResponse])
def get_my_marketplace_items(
    db: Session = Depends(get_db),
    current_user = Depends(require_role("service_provider"))
):
    """
    **Service Provider**: List items you have put up for sale.
    """
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    items = crud.get_sp_items(db, user_id)
    response = []
    for item in items:
        item_resp = schemas.ItemResponse.model_validate(item)
        if item.service_provider:
            item_resp.sp_name = item.service_provider.name
        if item.image_path:
            item_resp.image_url = f"{settings.CLOUDFRONT_BASE_URL}/{item.image_path}"
        response.append(item_resp)
    return response

@router.post("/checkout", response_model=schemas.OrderResponse)
def marketplace_checkout(
    request: schemas.CheckoutRequest,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Pet Owner/Admin**: Checkout items in the cart.
    - Marks items as unavailable.
    - Creates an order record.
    """
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    order = crud.create_order(db, user_id, request.item_ids)
    if not order:
        raise HTTPException(status_code=400, detail="One or more items are unavailable or not found")
    return order

@router.get("/admin/orders", response_model=List[schemas.OrderResponse])
def admin_monitor_orders(
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    **Admin Only**: Monitor all marketplace orders.
    """
    return crud.get_all_orders(db)
