import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional, Union
from app.core.dependencies import require_role, get_current_user
from app.config.database import get_db
from app.authentication.models import UsersRegistration
from app.utils.notifications import notify_tip_approved, notify_admins, send_admin_notification_task
from app.utils.audit import log_action_task
from . import crud, schemas

from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
import requests
import logging

logger = logging.getLogger(__name__)


async def _upload_image_to_s3(file: UploadFile, tip_id: str):
    """Helper function to upload image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.TIP_IMAGE]
        file_content = await file.read()
        file_size = len(file_content)
        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'.")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if file_size > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(tip_id), entity_id=str(tip_id), mime_type=mime_type)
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

router = APIRouter(prefix="/tips", tags=["Pet Tips"])


# ==================== STATIC ROUTES FIRST ====================
# These MUST come before any /{tip_id} routes to avoid route conflicts

@router.get("/", response_model=List[schemas.TipOut])
def read_tips(
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # All authenticated users (superadmin, admin, service_provider, pet_owner) can read
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="You do not have permission to read tips")
    skip = (page - 1) * limit
    # Admins can see all tips, others see only published tips
    if user_role == "admin" or user_role == "superadmin":
        return crud.get_all_tips(db, skip=skip, limit=limit)
    return crud.get_tips(db, skip=skip, limit=limit)


@router.get("/public", response_model=List[schemas.TipOut])
def read_public_tips(
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """
    Public Endpoint: Get all approved/published tips.
    """
    skip = (page - 1) * limit
    return crud.get_tips(db, skip=skip, limit=limit)


@router.get("/pending", response_model=List[schemas.TipOut])
def list_pending_tips(page: int = 1, limit: int = 10, db: Session = Depends(get_db), current_user: dict = Depends(require_role("admin"))):
    skip = (page - 1) * limit
    return crud.get_pending_tips(db, skip=skip, limit=limit)


@router.get("/pending-actions", response_model=List[schemas.TipOut])
def list_tips_with_pending_actions(
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    skip = (page - 1) * limit
    return crud.get_tips_with_pending_actions(db, skip=skip, limit=limit)


@router.get("/mine", response_model=List[schemas.TipOut])
def list_my_tips(page: int = 1, limit: int = 10, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    skip = (page - 1) * limit
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    return crud.get_tips_by_user(db, user_id, skip=skip, limit=limit)


@router.post("/", response_model=schemas.TipOut)
async def create_tip(
    name: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    image: Union[UploadFile, str, None] = File(None),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Allow superadmin, admin, service_provider, or pet_owner to create
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to create tips")
    
    # Extract user info - handle both dict (admin) and object (regular user)
    if isinstance(current_user, dict):
        user_id = None  # Admin - no user_id in DB
        user_role = current_user["role"]
        user_name = current_user.get("name", "Admin")
    else:
        user_id = current_user.user_id
        user_role = current_user.role
        user_name = current_user.name or "Unknown"

    tip_data = schemas.TipCreate(name=name, title=title, description=description)
    # Create tip first, image_url is None initially
    new_tip = crud.create_tip(
        db,
        tip_data,
        user_id,
        user_role,
        user_name,
        image_url=None
    )

    # If image is uploaded, upload to S3 and save only the S3 object key to image_url
    if image and hasattr(image, 'filename') and image.filename:
        try:
            s3_key = await _upload_image_to_s3(image, str(new_tip.id))
            new_tip.image_url = s3_key
            db.commit()
            db.refresh(new_tip)
        except Exception as e:
            logger.error(f"S3 upload error in create_tip: {e}")
            raise

    # Notify Admins if not created by admin (Background)
    if user_role not in ("admin", "superadmin") and background_tasks:
        background_tasks.add_task(
            send_admin_notification_task,
            title="💡 New Tip Submitted",
            body=f"'{title}' submitted by {user_name} is pending review.",
            data={"tip_id": str(new_tip.id), "screen": "admin_tip_list", "type": "new_tip_pending"}
        )

    # Audit Log
    if background_tasks:
        background_tasks.add_task(
            log_action_task,
            action="create_tip",
            entity_type="tip",
            entity_id=str(new_tip.id),
            actor_id=user_id,
            actor_role=user_role,
            actor_email=current_user["email"] if isinstance(current_user, dict) else getattr(current_user, "email", None),
            details={
                "tip_title": title,
                "is_published": new_tip.is_published
            }
        )

    return new_tip


# ==================== DYNAMIC ROUTES (with {tip_id}) ====================
# These must come AFTER all static routes

@router.get("/public/{tip_id}", response_model=schemas.TipOut)
def read_public_tip(
    tip_id: str,
    db: Session = Depends(get_db)
):
    """
    Public Endpoint: Get a specific approved/published tip.
    """
    try:
        tip_uuid = uuid.UUID(tip_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid tip_id format. Must be a valid UUID.")

    tip = crud.get_public_tip(db, tip_uuid)
    if not tip:
        raise HTTPException(status_code=404, detail="Tip not found")
    return tip


@router.get("/{tip_id}", response_model=schemas.TipOut)
def read_tip_by_id(
    tip_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin Endpoint: Get any tip by ID (published or unpublished).
    """
    try:
        tip_uuid = uuid.UUID(tip_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid tip_id format. Must be a valid UUID.")
    
    tip = crud.get_tip(db, tip_uuid)
    if not tip:
        raise HTTPException(status_code=404, detail="Tip not found")
    return tip


@router.put("/{tip_id}", response_model=schemas.TipOut)
async def update_tip(
    tip_id: str,
    title: str = Form(...),
    description: str = Form(...),
    image: Union[UploadFile, str, None] = File(None),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Only superadmin, admin, service_provider, or pet_owner can request update
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to update tips")
    
    try:
        tip_uuid = uuid.UUID(tip_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid tip_id format. Must be a valid UUID.")
    db_tip = crud.get_tip(db, tip_uuid)
    if not db_tip:
        raise HTTPException(status_code=404, detail="Tip not found")

    # Extract user info
    user_name = current_user.get("name", "") if isinstance(current_user, dict) else (current_user.name or "")

    # Only creator or admin can update
    if db_tip.creator_name != user_name and user_role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Not authorized to update this tip")
    # Handle image upload
    image_url = None
    if image and hasattr(image, 'filename') and image.filename:
        image_url = await _upload_image_to_s3(image, str(tip_id))

    # Admin/superadmin: apply update immediately
    if user_role in ("admin", "superadmin"):
        tip_update = schemas.TipUpdate(title=title, description=description)
        return crud.update_tip(db, db_tip, tip_update, image_url or db_tip.image_url)
    
    # Non-admin: store as pending update for admin approval
    update_data = {"title": title, "description": description}
    if image_url:
        update_data["image_url"] = image_url
    updated_tip = crud.request_update_tip(db, db_tip, update_data)
    
    # Notify Admins (Background)
    if background_tasks:
        background_tasks.add_task(
            send_admin_notification_task,
            title="💡 Tip Update Requested",
            body=f"Update requested for '{db_tip.title}' by {user_name}.",
            data={"tip_id": str(db_tip.id), "screen": "admin_tip_list", "type": "tip_update_pending"}
        )

    # Audit Log
    if background_tasks:
        background_tasks.add_task(
            log_action_task,
            action="update_tip",
            entity_type="tip",
            entity_id=str(db_tip.id),
            actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
            actor_role=user_role,
            details={
                "tip_title": db_tip.title,
                "update_type": "request_approval" if user_role not in ("admin", "superadmin") else "direct"
            }
        )
    
    return updated_tip


@router.delete("/{tip_id}")
def delete_tip(
    tip_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Only superadmin, admin, service_provider, or pet_owner can request delete
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to delete tips")
    
    try:
        tip_uuid = uuid.UUID(tip_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid tip_id format. Must be a valid UUID.")
    db_tip = crud.get_tip(db, tip_uuid)
    if not db_tip:
        raise HTTPException(status_code=404, detail="Tip not found")

    # Extract user info
    user_name = current_user.get("name", "") if isinstance(current_user, dict) else (current_user.name or "")

    # Only creator or admin can delete
    if db_tip.creator_name != user_name and user_role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Not authorized to delete this tip")

    # Admin/superadmin: delete immediately
    if user_role in ("admin", "superadmin"):
        crud.delete_tip(db, db_tip)
        return {"detail": "Tip deleted successfully"}
    
    # Non-admin: mark as pending delete for admin approval
    crud.request_delete_tip(db, db_tip)
    return {"detail": "Tip deletion request submitted for admin approval"}


@router.post("/{tip_id}/moderate", response_model=schemas.TipOut)
def moderate_tip(
    tip_id: str,
    moderation: schemas.ModerationAction,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin Endpoint: Perform moderation actions on a tip.
    
    **Actions:**
    - `approve_creation`: Approve and publish a newly created tip
    - `approve_update`: Apply pending update changes to the tip
    - `reject_update`: Discard pending update changes (keeps original content)
    - `approve_delete`: Confirm deletion request and permanently delete the tip
    - `reject_delete`: Cancel the pending deletion request
    
    **Request Body:**
    ```json
    {
        "action": "approve_creation",
        "reason": "optional reason for audit trail"
    }
    ```
    
    **Error Responses:**
    - 404: Tip not found
    - 400: Invalid action for current tip state (e.g., no pending update exists)
    - 422: Invalid tip_id format or invalid action value
    """
    # Validate UUID format
    try:
        tip_uuid = uuid.UUID(tip_id)
    except ValueError:
        raise HTTPException(
            status_code=422, 
            detail="Invalid tip_id format. Must be a valid UUID."
        )
    
    # Fetch the tip
    db_tip = crud.get_tip(db, tip_uuid)
    if not db_tip:
        raise HTTPException(status_code=404, detail="Tip not found")
    
    # Route action to appropriate handler
    action = moderation.action
    
    # Smart Auto-Detection for simplified actions (copied from blogs)
    if action == "approve":
        if db_tip.pending_update:
            action = "approve_update"
        elif db_tip.pending_delete:
            action = "approve_delete"
        elif not db_tip.is_published:
            action = "approve_creation"
        else:
            raise HTTPException(status_code=400, detail="Nothing to approve for this tip")
            
    elif action == "reject":
        if db_tip.pending_update:
            action = "reject_update"
        elif db_tip.pending_delete:
            action = "reject_delete"
        elif not db_tip.is_published: # Added this block
            action = "reject_creation"
        else:
            raise HTTPException(status_code=400, detail="Nothing to reject")
            
    elif action == "delete":
        # Force delete for admin
        action = "approve_delete"
        if not db_tip.pending_delete:
             # Just set it so we can use the same logic or call delete directly
             pass 

    match action:
        case "approve_creation":
            if db_tip.is_published:
                raise HTTPException(
                    status_code=400, 
                    detail="Tip is already published"
                )
            result = crud.approve_tip(db, tip_uuid)
            if not result:
                raise HTTPException(status_code=404, detail="Tip not found")
            
            # --- Trigger Notification ---
            if result.user_id:
                notify_tip_approved(db, result.user_id, result.id, result.title)

            return result
            
        case "reject_creation":
            if db_tip.is_published:
                raise HTTPException(
                    status_code=400, 
                    detail="Cannot reject creation for a published tip"
                )
            
            # crud.delete_tip takes the object, not ID
            crud.delete_tip(db, db_tip)
            
            return schemas.TipOut(
                id=tip_uuid,
                name=db_tip.name,
                title=db_tip.title,
                description="[REJECTED/DELETED]",
                creator_role=db_tip.creator_role,
                creator_name=db_tip.creator_name,
                is_published=False,
                created_at=db_tip.created_at,
                updated_at=db_tip.updated_at
            )
            
        case "approve_update":
            if not db_tip.pending_update:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending update to approve"
                )
            result = crud.approve_update_tip(db, tip_uuid)
            if not result:
                raise HTTPException(
                    status_code=404, 
                    detail="Tip not found or no pending update"
                )
            return result
            
        case "reject_update":
            if not db_tip.pending_update:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending update to reject"
                )
            result = crud.reject_update_tip(db, tip_uuid)
            if not result:
                raise HTTPException(status_code=404, detail="Tip not found")
            return result
            
        case "approve_delete":
            if not db_tip.pending_delete:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending deletion request"
                )
            deleted = crud.approve_delete_tip(db, tip_uuid)
            if not deleted:
                raise HTTPException(
                    status_code=404, 
                    detail="Tip not found or no pending delete"
                )
            # Return a minimal response for deleted resource
            return schemas.TipOut(
                id=tip_uuid,
                name=db_tip.name,
                title=db_tip.title,
                description="[DELETED]",
                creator_role=db_tip.creator_role,
                creator_name=db_tip.creator_name,
                is_published=False
            )
            
        case "reject_delete":
            if not db_tip.pending_delete:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending deletion request to reject"
                )
            result = crud.reject_delete_tip(db, tip_uuid)
            if not result:
                raise HTTPException(status_code=404, detail="Tip not found")
            return result