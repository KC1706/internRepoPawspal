from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, BackgroundTasks
from uuid import UUID
from typing import List, Optional
from sqlalchemy.orm import Session
from app.config.database import get_db
from app.utils.blogs import save_image
from app.core.dependencies import require_role, get_current_user
from fastapi import status
from app.authentication.models import UsersRegistration
from app.authentication.models import UsersRegistration
from app.authentication.models import UsersRegistration
from app.utils.notifications import notify_blog_approved, notify_admins, send_admin_notification_task
from app.utils.audit import log_action_task
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
import requests
import logging

logger = logging.getLogger(__name__)

from . import crud, schemas

async def _upload_image_to_s3(file: UploadFile, blog_id: str):
    """Helper function to upload image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.BLOG_IMAGE]
        file_content = await file.read()
        file_size = len(file_content)
        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'.")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if file_size > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(blog_id), entity_id=str(blog_id), mime_type=mime_type)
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

router = APIRouter(prefix="/blogs", tags=["Blogs"])




# ==================== STATIC ROUTES FIRST ====================
# These MUST come before any /{blog_id} routes to avoid route conflicts

@router.get("/", response_model=List[schemas.BlogResponse])
def read_blogs(page: int = 1, limit: int = 10, db: Session = Depends(get_db)):
    skip = (page - 1) * limit
    return crud.get_blogs(db, skip=skip, limit=limit)


@router.get("/public", response_model=List[schemas.BlogResponse])
def read_public_blogs(page: int = 1, limit: int = 10, db: Session = Depends(get_db)):
    """
    Public Endpoint: Get all approved/published blogs.
    """
    skip = (page - 1) * limit
    return crud.get_blogs(db, skip=skip, limit=limit)


@router.get("/pending", response_model=List[schemas.BlogResponse])
def list_pending_blogs(page: int = 1, limit: int = 10, db: Session = Depends(get_db), current_user: dict = Depends(require_role("admin"))):
    skip = (page - 1) * limit
    return crud.get_pending_blogs(db, skip=skip, limit=limit)


@router.get("/pending-actions", response_model=List[schemas.BlogResponse])
def list_blogs_with_pending_actions(
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    skip = (page - 1) * limit
    return crud.get_blogs_with_pending_actions(db, skip=skip, limit=limit)


@router.get("/mine", response_model=List[schemas.BlogResponse])
def list_my_blogs(page: int = 1, limit: int = 10, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    skip = (page - 1) * limit
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    return crud.get_blogs_by_user(db, user_id, skip=skip, limit=limit)


@router.post("/", response_model=schemas.BlogResponse)
async def create_blog(
    name: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    image: Optional[UploadFile] = File(None),
    background_tasks: BackgroundTasks = None, # Default None to avoid breaking if mistakenly called without
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Allow admin, service_provider, or pet_owner to create
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to create blogs")
    
    # Extract user info
    if isinstance(current_user, dict):
        user_id = None
        user_name = current_user.get("name", "Unknown")
    else:
        user_id = current_user.user_id
        user_name = getattr(current_user, "name", "Unknown")

    blog = schemas.BlogCreate(name=name, title=title, description=description)
    new_blog = crud.create_blog(db, blog, user_id, user_name, image_path=None)

    # If image is uploaded, upload to S3 and save only the S3 object key to the 'image' field
    if image and hasattr(image, 'filename') and image.filename:
        key = await _upload_image_to_s3(image, str(new_blog.id))
        new_blog.image = key
        db.commit()
        db.refresh(new_blog)
    
    # Notify Admins if not created by admin
    if user_role not in ("admin", "superadmin") and background_tasks:
        background_tasks.add_task(
            send_admin_notification_task,
            title="📝 New Blog Submitted",
            body=f"'{title}' submitted by {user_name} is pending review.",
            data={"blog_id": str(new_blog.id), "screen": "admin_blog_list", "type": "new_blog_pending"}
        )
    
    # Audit Log
    if background_tasks:
        background_tasks.add_task(
            log_action_task,
            action="create_blog",
            entity_type="blog",
            entity_id=str(new_blog.id),
            actor_id=user_id,
            actor_role=user_role,
            actor_email=current_user["email"] if isinstance(current_user, dict) else getattr(current_user, "email", None),
            details={
                "blog_title": title,
                "is_published": new_blog.is_published
            }
        )

    return new_blog


# ==================== DYNAMIC ROUTES (with {blog_id}) ====================
# These must come AFTER all static routes

@router.get("/public/{blog_id}", response_model=schemas.BlogResponse)
def read_public_blog(blog_id: UUID, db: Session = Depends(get_db)):
    """
    Public Endpoint: Get a specific approved/published blog.
    """
    blog = crud.get_public_blog(db, blog_id)
    if not blog:
        raise HTTPException(status_code=404, detail="Blog not found")
    return blog


@router.get("/{blog_id}", response_model=schemas.BlogResponse)
def read_blog_by_id(
    blog_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin Endpoint: Get any blog by ID (published or unpublished).
    """
    blog = crud.get_blog(db, blog_id)
    if not blog:
        raise HTTPException(status_code=404, detail="Blog not found")
    return blog


@router.put("/{blog_id}", response_model=schemas.BlogResponse)
async def update_blog(
    blog_id: UUID,
    title: str = Form(...),
    description: str = Form(...),
    image: Optional[UploadFile] = File(None),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Allow admin, service_provider, or pet_owner to request update
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to update blogs")
    
    # Handle image upload - ignore if string or None
    image_path = None
    if isinstance(image, UploadFile) and image.filename:
        image_path = await _upload_image_to_s3(image, str(blog_id))
    
    # Admin/superadmin: apply update immediately
    if user_role in ("admin", "superadmin"):
        blog_data = schemas.BlogUpdate(title=title, description=description)
        updated = crud.update_blog(db, blog_id, blog_data, image_path=image_path)
        if not updated:
            raise HTTPException(status_code=404, detail="Blog not found")
        return updated
    
    # Non-admin: store as pending update for admin approval
    update_data = {"title": title, "description": description}
    if image_path:
        update_data["image"] = image_path
    updated = crud.request_update_blog(db, blog_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Blog not found")
        
    # Notify Admins (Background)
    if background_tasks:
        background_tasks.add_task(
            send_admin_notification_task,
            title="📝 Blog Update Requested",
            body=f"Update requested for '{updated.title}' by {(current_user.name if not isinstance(current_user, dict) else 'Unknown')}.",
            data={"blog_id": str(updated.id), "screen": "admin_blog_list", "type": "blog_update_pending"}
        )

    # Audit Log
    if background_tasks:
        background_tasks.add_task(
            log_action_task,
            action="update_blog",
            entity_type="blog",
            entity_id=str(updated.id),
            actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
            actor_role=user_role,
            details={
                "blog_title": updated.title,
                "update_type": "request_approval" if user_role not in ("admin", "superadmin") else "direct"
            }
        )
    
    return updated


@router.delete("/{blog_id}")
def delete_blog(
    blog_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Allow admin, service_provider, or pet_owner to request delete
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ("superadmin", "admin", "service_provider", "pet_owner"):
        raise HTTPException(status_code=403, detail="Not authorized to delete blogs")
    
    # Admin/superadmin: delete immediately
    if user_role in ("admin", "superadmin"):
        success = crud.delete_blog(db, blog_id)
        if not success:
            raise HTTPException(status_code=404, detail="Blog not found")
        return {"message": "Blog deleted successfully"}
    
    # Non-admin: mark as pending delete for admin approval
    result = crud.request_delete_blog(db, blog_id)
    if not result:
        raise HTTPException(status_code=404, detail="Blog not found")
    return {"message": "Blog deletion request submitted for admin approval"}


@router.post("/{blog_id}/moderate", response_model=schemas.BlogResponse)
def moderate_blog(
    blog_id: UUID,
    moderation: schemas.ModerationAction,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin Endpoint: Perform moderation actions on a blog.
    
    **Actions:**
    - `approve_creation`: Approve and publish a newly created blog
    - `approve_update`: Apply pending update changes to the blog
    - `reject_update`: Discard pending update changes (keeps original content)
    - `approve_delete`: Confirm deletion request and permanently delete the blog
    - `reject_delete`: Cancel the pending deletion request
    
    **Request Body:**
    ```json
    {
        "action": "approve_creation",
        "reason": "optional reason for audit trail"
    }
    ```
    
    **Error Responses:**
    - 404: Blog not found
    - 400: Invalid action for current blog state (e.g., no pending update exists)
    - 422: Invalid blog_id format or invalid action value
    """
    # Fetch the blog
    db_blog = crud.get_blog(db, blog_id)
    if not db_blog:
        raise HTTPException(status_code=404, detail="Blog not found")
    
    # Route action to appropriate handler
    action = moderation.action
    
    # Smart Auto-Detection for simplified actions
    if action == "approve":
        if db_blog.pending_update:
            action = "approve_update"
        elif db_blog.pending_delete:
            action = "approve_delete"
        elif not db_blog.is_published:
            action = "approve_creation"
        else:
            raise HTTPException(status_code=400, detail="Nothing to approve for this blog")
            
    elif action == "reject":
        if db_blog.pending_update:
            action = "reject_update"
        elif db_blog.pending_delete:
            action = "reject_delete"
        elif not db_blog.is_published:
            action = "reject_creation"
        else:
            raise HTTPException(status_code=400, detail="Nothing to reject")
            
    elif action == "delete":
        # Force delete for admin
        action = "approve_delete"
        if not db_blog.pending_delete:
             # Just set it so we can use the same logic or call delete directly
             pass 

    match action:
        case "approve_creation":
            if db_blog.is_published:
                raise HTTPException(
                    status_code=400, 
                    detail="Blog is already published"
                )
            result = crud.approve_blog(db, blog_id)
            if not result:
                raise HTTPException(status_code=404, detail="Blog not found")
            
            # --- Trigger Notification ---
            if result.user_id:
                notify_blog_approved(db, result.user_id, result.id, result.title)

            return result
        
        case "reject_creation":
            # Treat rejection of a new blog as deletion (since we don't have a 'rejected' status)
            if db_blog.is_published:
                raise HTTPException(
                    status_code=400, 
                    detail="Cannot reject creation for a published blog"
                )
            
            success = crud.delete_blog(db, blog_id)
            if not success:
                raise HTTPException(status_code=404, detail="Blog not found")
                
            return schemas.BlogResponse(
                id=blog_id,
                name=db_blog.name,
                title=db_blog.title,
                description="[REJECTED/DELETED]",
                is_published=False
            )
            
        case "approve_update":
            if not db_blog.pending_update:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending update to approve"
                )
            result = crud.approve_update_blog(db, blog_id)
            if not result:
                raise HTTPException(
                    status_code=404, 
                    detail="Blog not found or no pending update"
                )
            return result
            
        case "reject_update":
            if not db_blog.pending_update:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending update to reject"
                )
            result = crud.reject_update_blog(db, blog_id)
            if not result:
                raise HTTPException(status_code=404, detail="Blog not found")
            return result
            
        case "approve_delete":
            # If manually called 'delete' or 'approve_delete'
            deleted = crud.approve_delete_blog(db, blog_id)
            # If not pending but admin forced it via 'delete' mapping? 
            # crud.approve_delete checks pending_delete. 
            # Let's fallback to direct delete if simplified 'delete' action was used and no pending flag 
            if not deleted and moderation.action == "delete":
                 crud.delete_blog(db, blog_id)
                 return schemas.BlogResponse(
                    id=blog_id,
                    name=db_blog.name,
                    title=db_blog.title,
                    description="[DELETED]",
                    is_published=False
                )

            if not deleted:
                raise HTTPException(
                    status_code=404, 
                    detail="Blog not found or no pending delete"
                )
            # Return a minimal response for deleted resource
            return schemas.BlogResponse(
                id=blog_id,
                name=db_blog.name,
                title=db_blog.title,
                description="[DELETED]",
                is_published=False
            )
            
        case "reject_delete":
            if not db_blog.pending_delete:
                raise HTTPException(
                    status_code=400, 
                    detail="No pending deletion request to reject"
                )
            result = crud.reject_delete_blog(db, blog_id)
            if not result:
                raise HTTPException(status_code=404, detail="Blog not found")
            return result