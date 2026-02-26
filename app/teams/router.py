from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import Optional
from app.config.database import get_db
from app.core.dependencies import require_role
from app.utils.s3.upload_types import uploadType
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
from app.config.settings import settings
from app.teams.models import SectionEnum
import requests
import logging
from . import schemas, crud

router = APIRouter(prefix="/teams", tags=["teams"])
logger = logging.getLogger(__name__)

async def _upload_image_to_s3(file: UploadFile, team_id: str):
    """Helper function to upload image to S3"""
    try:
        rules = UPLOAD_RULES[uploadType.TEAM_IMAGE]
        file_content = await file.read()
        file_size = len(file_content)
        mime_type = file.content_type or "application/octet-stream"
        
        if mime_type not in rules["mime_types"]:
            raise HTTPException(status_code=400, detail=f"Invalid file type '{mime_type}'.")
        
        max_size = rules["max_size_mb"] * 1024 * 1024
        if file_size > max_size:
            raise HTTPException(status_code=400, detail=f"File too large. Max {rules['max_size_mb']}MB")

        object_key = generate_object_key(rules["path"], user_id=str(team_id), entity_id=str(team_id), mime_type=mime_type)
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

@router.post("/admin/create", response_model=schemas.TeamResponse)
async def create_team(
    name: str = Form(...),
    position: str = Form(...),
    section: str = Form(...),  # String to handle underscores via schema validator
    linkedin_url: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db), 
    current_user = Depends(require_role("admin"))
):
    try:
        # Validate and normalize data (handles Board_of_Directors -> Board of Directors)
        team_data = {
            "name": name, 
            "position": position, 
            "section": section, 
            "linkedin_url": linkedin_url
        }
        team_create = schemas.TeamCreate(**team_data)
        
        db_team = crud.create_team(db, team_create)
        if not db_team:
            raise HTTPException(status_code=400, detail="Team creation failed")
            
        if image:
            key = await _upload_image_to_s3(image, str(db_team.id))
            db_team.image_path = key
            db.commit()
            db.refresh(db_team)
            
        return db_team
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/")
async def get_teams(db: Session = Depends(get_db)):
    try:
        return crud.get_teams_grouped_by_section(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/admin/{team_id}", response_model=schemas.TeamResponse)
async def get_team(team_id: str, db: Session = Depends(get_db), current_user = Depends(require_role("admin"))):
    team = crud.get_team_by_id(db, team_id)
    if not team: raise HTTPException(status_code=404, detail="Team not found")
    return team

@router.put("/admin/{team_id}", response_model=schemas.TeamResponse)
async def update_team(
    team_id: str, 
    name: Optional[str] = Form(None),
    position: Optional[str] = Form(None),
    section: Optional[str] = Form(None),
    linkedin_url: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db), 
    current_user=Depends(require_role("admin"))
):
    try:
        db_team = crud.get_team_by_id(db, team_id)
        if not db_team: raise HTTPException(status_code=404, detail="Team not found")
        
        update_data = {}
        if name: update_data["name"] = name
        if position: update_data["position"] = position
        if section: update_data["section"] = section
        if linkedin_url: update_data["linkedin_url"] = linkedin_url
        
        if update_data:
            team_update = schemas.TeamUpdate(**update_data)
            crud.update_team(db, db_team, team_update)
            
        if image:
            key = await _upload_image_to_s3(image, team_id)
            db_team.image_path = key
            db.commit()
            db.refresh(db_team)
            
        return db_team
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/admin/{team_id}", status_code=status.HTTP_200_OK)
async def delete_team(team_id: str, db: Session = Depends(get_db), current_user = Depends(require_role("admin"))):
    try:
        db_team = crud.get_team_by_id(db, team_id)
        if not db_team: raise HTTPException(status_code=404, detail="Team not found")
        db.delete(db_team)
        db.commit()
        return {"message": "Team deleted"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/admin/{team_id}/upload-image")
async def upload_team_image(
    team_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """Dedicated image upload endpoint"""
    try:
        team = crud.get_team_by_id(db, team_id)
        if not team: raise HTTPException(status_code=404, detail="Team not found")
        
        key = await _upload_image_to_s3(file, team_id)
        team.image_path = key
        db.commit()
        db.refresh(team)
        
        return {
            "message": "Image uploaded successfully",
            "object_key": key,
            "public_url": f"{settings.CLOUDFRONT_BASE_URL}/{key}",
            "team_member": team
        }
    except HTTPException: raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
