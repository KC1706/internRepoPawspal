from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import uuid

from app.config.database import get_db
from app.core.dependencies import get_current_user, require_role
from app.adoption import schemas, crud
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
import requests
import logging

logger = logging.getLogger(__name__)

from app.utils.notifications import notify_po_adoption_inquiry


router = APIRouter(prefix="/adoption", tags=["Adoption"])

async def _upload_adoption_image(file: UploadFile, adoption_id: UUID) -> str:
    """Helper to upload adoption image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.ADOPTION_IMAGE]
        file_content = await file.read()
        
        # Reset cursor for potential retry or just good practice (though read() usually consumes it)
        # file.file.seek(0) 

        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'. Allowed: {rules['mime_types']}")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if len(file_content) > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(adoption_id), entity_id=str(adoption_id), mime_type=mime_type)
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
        logger.error(f"Adoption S3 Upload Error: {e}")
        raise HTTPException(status_code=500, detail=f"Image upload failed: {str(e)}")

@router.post("/", response_model=schemas.AdoptionResponse)
async def create_adoption_post(
    background_tasks: BackgroundTasks,
    adoption_data: str = Form(..., description="JSON string of AdoptionCreate"),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Private**: Create a new adoption post.
    - **Restricted To**: Pet Owners (for their pets) and Admins (System-wide).
    - Service Providers **cannot** create posts.
    """
    import json
    from pydantic import ValidationError
    
    # 1. Strict Role Check
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ["pet_owner", "admin", "superadmin"]:
         raise HTTPException(status_code=403, detail="Only Pet Owners and Admins can create adoption posts.")

    # 2. Parse JSON
    try:
        data_dict = json.loads(adoption_data)
        adoption_obj = schemas.AdoptionCreate(**data_dict)
    except (json.JSONDecodeError, ValidationError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid adoption data: {str(e)}")
        
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    
    # 3. Create
    new_post = crud.create_adoption_post(db, adoption_obj, user_id, image_path=None)
    
    # 4. Upload Image
    if image:
        try:
            key = await _upload_adoption_image(image, new_post.id)
            new_post.image_path = key
            db.commit()
            db.refresh(new_post)
            
            # Notify Admins (Background Task/Immediate)
            from app.utils.notifications import notify_admin_new_adoption_post
            # notify_admin_new_adoption_post is sync and uses DB, so we run it directly or wrap.
            # It's better to wrap in background task if possible, BUT we are already in async func.
            # Existing code ran it synchronously. Using background_tasks is safer for latency.
            
            def notify_task(post_id, owner_name, pet_name):
                 # Create new session for background task
                from app.config.database import SessionLocal
                from app.utils.notifications import notify_admin_new_adoption_post
                db_bg = SessionLocal()
                try:
                    notify_admin_new_adoption_post(
                        db=db_bg,
                        owner_name=owner_name,
                        pet_name=pet_name,
                        post_id=post_id
                    )
                finally:
                    db_bg.close()

            background_tasks.add_task(
                notify_task, 
                new_post.id, 
                current_user.name if hasattr(current_user, "name") else "A User",
                new_post.name
            )

        except Exception as e:
            db.delete(new_post) # Rollback on upload failure
            db.commit()
            raise e

    # Audit Log
    from app.utils.audit import log_action_task
    background_tasks.add_task(
        log_action_task,
        action="create_adoption_post",
        entity_type="adoption_post",
        entity_id=str(new_post.id),
        actor_id=user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else current_user.email,
        actor_role=user_role,
        details={
            "pet_name": new_post.name,
            "breed": new_post.breed
        }
    )

    return new_post


@router.get("/", response_model=List[schemas.AdoptionResponse])
def get_all_adoption_posts(
    skip: int = 0, 
    limit: int = 100, 
    species: Optional[str] = None,
    breed: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    🌍 **Public Feed**: Get all available adoption posts.
    - Returns minimal details for list view.
    """
    return crud.get_adoption_posts(
        db, 
        skip=skip, 
        limit=limit,
        species=species,
        breed=breed,
        search=search
    )


@router.get("/public/{id}", response_model=schemas.AdoptionResponse)
def get_public_adoption_details(
    id: UUID, 
    db: Session = Depends(get_db)
):
    """
    🌍 **Public Details**: Get full details of an adoption post.
    - Optimized for public viewing.
    """
    post = crud.get_adoption_post_by_id(db, id)
    if not post:
        raise HTTPException(status_code=404, detail="Adoption post not found")
    return post

@router.delete("/{id}")
def delete_adoption_post(
    id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Delete adoption post.
    - **Admin/Superadmin**: Can delete any post.
    - **Service Provider**: Can delete ONLY their own posts.
    """
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    
    # Fetch post for logging details
    post = crud.get_adoption_post_by_id(db, id)
    post_name = post.name if post else "Unknown Pet"
    post_breed = post.breed if post else "Unknown"

    success = crud.delete_adoption_post(db, id, user_id, user_role)
    if not success:
         raise HTTPException(status_code=404, detail="Post not found or you don't have permission")
    
    # Audit Log
    from app.utils.audit import log_action_task
    background_tasks.add_task(
        log_action_task,
        action="delete_adoption_post",
        entity_type="adoption_post",
        entity_id=str(id),
        actor_id=user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else current_user.email,
        actor_role=user_role,
        details={
            "pet_name": post_name,
            "breed": post_breed
        }
    )

    return {"message": "Adoption post deleted successfully"}

@router.post("/{id}/inquiry", status_code=status.HTTP_200_OK)
def send_adoption_inquiry(
    id: UUID,
    inquiry: schemas.AdoptionInquiry,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    **Private**: Send an inquiry about an adoption post.
    - **Restricted To**: Pet Owners and Admins only.
    - Triggers a push notification to the pet owner.
    """
    # Role Check
    user_role = (current_user["role"] if isinstance(current_user, dict) else current_user.role).lower()
    if user_role not in ["pet_owner", "admin", "superadmin"]:
         raise HTTPException(status_code=403, detail="Only Pet Owners and Admins can send inquiries.")

    post = crud.get_adoption_post_by_id(db, id)
    if not post:
        raise HTTPException(status_code=404, detail="Adoption post not found")
        
    from app.utils.notifications import notify_po_adoption_inquiry
    
    # Check if owner exists (might be null if admin created it without owner_id)
    if not post.owner_id:
        # If it's a shelter/admin post, we might want to notify admins instead?
        # For now, just return success if no owner to notify, or error.
        # Let's assume most have owner_id.
        return {"message": "Inquiry sent (No owner to notify)"}

    notify_po_adoption_inquiry(
        db=db,
        owner_id=post.owner_id,
        pet_name=post.name,
        inquirer_name=inquiry.inquirer_name,
        inquiry_id=str(uuid.uuid4()) # Generate a virtual ID since we don't save it
    )
    
    return {"message": "Inquiry sent successfully"}

