from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from sqlalchemy.orm import Session
from uuid import UUID

from app.config.database import get_db
from . import crud, models, schemas
from app.core.dependencies import get_current_user
from app.service_providers import crud as sp_crud

router = APIRouter(prefix="/services", tags=["services"])

# ------------------------------------------------
# Get single service
# ------------------------------------------------
@router.get("/{service_id}", response_model=schemas.ServiceResponse)
def get_service(service_id: UUID, db: Session = Depends(get_db)):
    service = crud.get_service_by_id(db, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    return schemas.ServiceResponse.model_validate(service)

# ------------------------------------------------
# Get services by service provider
# ------------------------------------------------
@router.get("/provider/{service_provider_id}", response_model=List[schemas.ServiceResponse])
def get_services_by_provider(service_provider_id: UUID, db: Session = Depends(get_db)):
    services = crud.get_services_by_provider(db, service_provider_id)
    return [schemas.ServiceResponse.model_validate(service) for service in services]

# ------------------------------------------------
# Get all services (public)
# ------------------------------------------------
@router.get("/", response_model=List[schemas.ServiceMiniResponse])
def get_all_services(db: Session = Depends(get_db)):
    services = crud.get_all_services(db)
    return [schemas.ServiceMiniResponse.model_validate(service) for service in services]

# ------------------------------------------------
# Create new service (only for verified service_provider role)
# ------------------------------------------------
@router.post("/", response_model=schemas.ServiceResponse)
def create_service(
    data: schemas.ServiceCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] if isinstance(current_user, dict) else current_user.role != "service_provider":
        raise HTTPException(status_code=403, detail="Only service providers can create services")

    # Verify the service provider profile exists and is approved
    sp = sp_crud.get_service_provider_by_id(db, current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id)
    if not sp:
        raise HTTPException(status_code=404, detail="Service provider profile not found. Please create a service provider profile first.")

    if sp.status != "approved":
        raise HTTPException(status_code=403, detail="Only verified service providers can create services. Please wait for admin approval.")

    # Create service - each service gets unique service_id but same service_provider_id
    created_service = crud.create_service(db, data, str(current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id))
    return schemas.ServiceResponse.model_validate(created_service)

# ------------------------------------------------
# Update service (only for the service provider who owns it)
# ------------------------------------------------
@router.put("/{service_id}", response_model=schemas.ServiceResponse)
def update_service(
    service_id: UUID,
    data: schemas.ServiceUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] if isinstance(current_user, dict) else current_user.role != "service_provider":
        raise HTTPException(status_code=403, detail="Only service providers can update services")

    # Get the service
    service = crud.get_service_by_id(db, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Check ownership
    if str(current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id) != str(service.service_provider_id):
        raise HTTPException(status_code=403, detail="You can only update your own services")

    update_data = data.model_dump(exclude_unset=True)
    updated_service = crud.update_service(db, service_id, data)
    if not updated_service:
        raise HTTPException(status_code=404, detail="Service not found")

    return schemas.ServiceResponse.model_validate(updated_service)

# ------------------------------------------------
# Delete service (only for the service provider who owns it)
# ------------------------------------------------
@router.delete("/{service_id}")
def delete_service(
    service_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] if isinstance(current_user, dict) else current_user.role != "service_provider":
        raise HTTPException(status_code=403, detail="Only service providers can delete services")

    # Get the service
    service = crud.get_service_by_id(db, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Check ownership
    if str(current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id) != str(service.service_provider_id):
        raise HTTPException(status_code=403, detail="You can only delete your own services")

    try:
        deleted = crud.delete_service(db, service_id)
        if deleted:
            return {"message": "Service deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail="Service not found")
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
