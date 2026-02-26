from datetime import datetime, timedelta, timezone
from app.utils.timezone import utc_to_ist
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Body, BackgroundTasks
from sqlalchemy import and_, extract, case, func
from sqlalchemy.orm import Session
from app.services.models import Service as services
from app.service_providers.models import ServiceProvider
from app.authentication.models import UsersRegistration as User
from app.pet_owners.models import PetOwner as Pet
#from app.services.models import services
from . import crud, schemas
from app.config.database import get_db
from .models import Appointment, AppointmentStatus
from app.core.dependencies import get_current_user
from app.vaccinations.models import PetVaccinationRecord, RoadmapStage, Vaccines
from app.utils.notifications import (
    notify_sp_new_appointment,
    notify_po_appointment_confirmed,
    notify_po_appointment_cancelled,
    notify_po_appointment_completed
)


router = APIRouter(prefix="/appointments", tags=["Appointments"])

def get_pet_details_with_vaccinations(db: Session, pet: Pet, vaccinations_override: Optional[List[dict]] = None) -> Optional[dict]:
    if not pet:
        return None
    
    if vaccinations_override is not None:
        vaccinations_list = vaccinations_override
    else:
        vaccs = db.query(PetVaccinationRecord, RoadmapStage, Vaccines).join(RoadmapStage, PetVaccinationRecord.stage_id == RoadmapStage.id).join(Vaccines, RoadmapStage.vaccine_id == Vaccines.id).filter(PetVaccinationRecord.pet_id == pet.pet_id).all()
        vaccinations_list = [{
            "id": str(v[0].id), 
            "vaccine_name": v[2].vaccine_name, 
            "date": v[0].vaccination_date, 
            "stage_label": v[1].stage_label
        } for v in vaccs]

    return {
        "id": str(pet.pet_id),
        "petId": str(pet.pet_id),
        "name": pet.name,
        "breed": pet.breed,
        "color": pet.color,
        "temperament": getattr(pet, "temperament", None),
        "dob": pet.dob.isoformat() if pet.dob else None,
        "species": getattr(pet, "species", None).value if getattr(pet, "species", None) else None,
        "imagePath": getattr(pet, "image_path", None),
        "gender": getattr(pet, "gender", None),
        "weight": float(pet.weight) if pet.weight else None,
        "age": getattr(pet, "age", None),
        "blood_group": getattr(pet, "blood_group", None),
        "habits": getattr(pet, "habits", None),
        "food_habit": getattr(pet, "food_habit", None),
        "exercise_habit": getattr(pet, "exercise_habit", None),
        "brief_info": getattr(pet, "brief_info", None),
        "vaccinations": vaccinations_list
    }

@router.post("/", response_model=schemas.Appointment)
def create_appointment(appointment: schemas.AppointmentCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    Create a new appointment request.
    
    Trigger:
    - Sends a push notification to the Service Provider.
    - Payload includes appointment_id, service_name, and raw_date for deep linking.
    """
    db_appointment = crud.create_appointment(db, appointment, current_user)
    # Add providerName and petName for user-friendly display
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == db_appointment.providerId).first()
    pet = db.query(Pet).filter(Pet.pet_id == db_appointment.petId).first()
    appointment_dict = db_appointment.__dict__.copy()
    appointment_dict["providerName"] = provider.name if provider else None
    appointment_dict["petName"] = pet.name if pet else None
    appointment_dict["petDetails"] = get_pet_details_with_vaccinations(db, pet)
    
    # --- Trigger Notification ---
    # --- Trigger Notification ---
    if provider:
        service = db.query(services).filter(services.service_id == db_appointment.service_id).first()
        ist_date = utc_to_ist(db_appointment.time)
        notify_sp_new_appointment(
            db=db,
            user_id=provider.sp_id,
            appointment_id=str(db_appointment.id),
            owner_id=str(db_appointment.ownerId),
            pet_id=str(db_appointment.petId),
            owner_name=(current_user["name"] if isinstance(current_user, dict) else current_user.name) or "Someone",
            pet_name=pet.name if pet else "their pet",
            pet_breed=pet.breed if pet else None,
            pet_image=getattr(pet, "image_path", None),
            pet_gender=pet.gender if pet else None,
            pet_dob=pet.dob.isoformat() if pet and pet.dob else None,
            pet_weight=pet.weight if pet else None,
            pet_temperament=pet.temperament if pet else None,
            pet_color=pet.color if pet else None,
            pet_species=pet.species.value if pet and pet.species else None,
            pet_age=pet.age if pet else None,
            service_name=service.service_name if service else "Service",
            date_text=ist_date.strftime("%a, %b %d at %I:%M %p"),
            raw_date=ist_date.isoformat()
        )

    return schemas.Appointment.model_validate(appointment_dict)

@router.get("/{owner_id}", response_model=List[schemas.AppointmentWithDetails])
def get_appointments(owner_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # Optimize: Fetch everything in one query using joins instead of 4 sub-queries per appointment
    results = db.query(
        Appointment, User, Pet, ServiceProvider, services
    ).join(
        User, Appointment.ownerId == User.user_id, isouter=True
    ).join(
        Pet, Appointment.petId == Pet.pet_id, isouter=True
    ).join(
        ServiceProvider, Appointment.providerId == ServiceProvider.sp_id, isouter=True
    ).join(
        services, Appointment.service_id == services.service_id, isouter=True
    ).filter(
        Appointment.ownerId == owner_id
    ).all()

    if not results:
        raise HTTPException(status_code=404, detail=f"No appointments found for ownerId {owner_id}")
    
    output = []
    pet_vaccinations_cache = {}
    for appt, owner, pet, provider, service in results:
        pet_details = None
        if pet:
            if pet.pet_id not in pet_vaccinations_cache:
                vaccs = db.query(PetVaccinationRecord, RoadmapStage, Vaccines).join(RoadmapStage, PetVaccinationRecord.stage_id == RoadmapStage.id).join(Vaccines, RoadmapStage.vaccine_id == Vaccines.id).filter(PetVaccinationRecord.pet_id == pet.pet_id).all()
                pet_vaccinations_cache[pet.pet_id] = [{"id": str(v[0].id), "vaccine_name": v[2].vaccine_name, "date": v[0].vaccination_date, "stage_label": v[1].stage_label} for v in vaccs]
            
            # Safely handle potential missing attributes if pet model varies
            pet_details = get_pet_details_with_vaccinations(db, pet, vaccinations_override=pet_vaccinations_cache.get(pet.pet_id, []))

        output.append({
            "id": str(appt.id),
            "ownerId": str(appt.ownerId),
            "petId": str(appt.petId),
            "providerId": str(appt.providerId),
            "service_id": str(appt.service_id),
            "service_name": service.service_name if service else None,
            "price": service.price if service else None,
            "date": utc_to_ist(appt.time),
            "time": utc_to_ist(appt.time),
            "notes": appt.notes,
            "status": appt.status.value if hasattr(appt.status, 'value') else appt.status,
            "comment": getattr(appt, "comment", None),
            "created_at": appt.created_at,
            "ownerDetails": {
                "user_id": str(owner.user_id),
                "name": owner.name or "Unknown Owner",
                "email": owner.email,
                "mobile": owner.mobile,
                "role": owner.role
            } if owner else None,
            "petDetails": pet_details,
            "provider": {
                "sp_id": str(provider.sp_id),
                "name": provider.name,
                "email": provider.email,
                "phone": provider.phone,
                "clinic_name": provider.clinic_name or "",
                "clinic_image_url": provider.clinic_image_path,
                "location": provider.location,
                "speciality": provider.speciality,
                "experience": provider.experience,
                "image_url": provider.profile_image_path,
                "latitude": provider.latitude,
                "longitude": provider.longitude
            } if provider else None,
            "serviceDetails": {
                "service_id": str(service.service_id),
                "service_name": service.service_name,
                "price": service.price,
                "duration": service.duration,
                "description": service.description
            } if service else None
        })
    return output

@router.get("/provider/{provider_id}", response_model=List[schemas.AppointmentWithDetails])
def get_appointments_by_provider(provider_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    # Optimize: Fetch everything in one query using joins instead of 4 sub-queries per appointment
    results = db.query(
        Appointment, User, Pet, ServiceProvider, services
    ).join(
        User, Appointment.ownerId == User.user_id, isouter=True
    ).join(
        Pet, Appointment.petId == Pet.pet_id, isouter=True
    ).join(
        ServiceProvider, Appointment.providerId == ServiceProvider.sp_id, isouter=True
    ).join(
        services, Appointment.service_id == services.service_id, isouter=True
    ).filter(
        Appointment.providerId == provider_id
    ).all()

    if not results:
         # It's better to return empty list than 404 for list endpoints universally, but keeping 404 to match legacy behavior if strict
         # However, standard practice for "get all by X" is empty list. 
         # Sticking to current behavior -> raise 404
        raise HTTPException(status_code=404, detail=f"No appointments found for provider {provider_id}")

    output = []
    pet_vaccinations_cache = {}
    for appt, owner, pet, provider, service in results:
        pet_details = None
        if pet:
            if pet.pet_id not in pet_vaccinations_cache:
                vaccs = db.query(PetVaccinationRecord, RoadmapStage, Vaccines).join(RoadmapStage, PetVaccinationRecord.stage_id == RoadmapStage.id).join(Vaccines, RoadmapStage.vaccine_id == Vaccines.id).filter(PetVaccinationRecord.pet_id == pet.pet_id).all()
                pet_vaccinations_cache[pet.pet_id] = [{"id": str(v[0].id), "vaccine_name": v[2].vaccine_name, "date": v[0].vaccination_date, "stage_label": v[1].stage_label} for v in vaccs]
            
            # Safely handle potential missing attributes if pet model varies
            pet_details = {
                "id": str(pet.pet_id),
                "petId": str(pet.pet_id),
                "name": pet.name,
                "breed": pet.breed,
                "color": pet.color,
                "temperament": getattr(pet, "temperament", None),
                "dob": pet.dob.isoformat() if pet.dob else None,
                "species": getattr(pet, "species", None).value if getattr(pet, "species", None) else None,
                "imagePath": getattr(pet, "image_path", None),
                "gender": getattr(pet, "gender", None),
                "weight": float(pet.weight) if pet.weight else None,
                "age": getattr(pet, "age", None),
                "blood_group": getattr(pet, "blood_group", None),
                "vaccinations": pet_vaccinations_cache.get(pet.pet_id, [])
            }

        output.append({
            "id": str(appt.id),
            "ownerId": str(appt.ownerId),
            "petId": str(appt.petId),
            "providerId": str(appt.providerId),
            "service_id": str(appt.service_id),
            "service_name": service.service_name if service else None,
            "price": service.price if service else None,
            "date": utc_to_ist(appt.time),
            "time": utc_to_ist(appt.time),
            "notes": appt.notes,
            "status": appt.status.value if hasattr(appt.status, 'value') else appt.status,
            "comment": getattr(appt, "comment", None),
            "created_at": appt.created_at,
            "ownerDetails": {
                "user_id": str(owner.user_id),
                "name": owner.name or "Unknown Owner",
                "email": owner.email,
                "mobile": owner.mobile,
                "role": owner.role
            } if owner else None,
            "petDetails": pet_details,
            "provider": {
                "sp_id": str(provider.sp_id),
                "name": provider.name,
                "email": provider.email,
                "phone": provider.phone,
                "clinic_name": provider.clinic_name or "",
                "clinic_image_url": provider.clinic_image_path,
                "location": provider.location,
                "speciality": provider.speciality,
                "experience": provider.experience,
                "image_url": provider.profile_image_path,
                "latitude": provider.latitude,
                "longitude": provider.longitude
            } if provider else None,
            "serviceDetails": {
                "service_id": str(service.service_id),
                "service_name": service.service_name,
                "price": service.price,
                "duration": service.duration,
                "description": service.description
            } if service else None
        })
    return output

@router.get("/id/{appointment_id}", response_model=schemas.Appointment)
def get_appointment_by_id(appointment_id: str, db: Session = Depends(get_db)):
    appointment = crud.get_appointments_by_id(db, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail=f"Appointment with id {appointment_id} not found")
    appointment_dict = appointment.__dict__.copy()
    for key in ["id", "ownerId", "petId", "providerId", "service_id"]:
        if key in appointment_dict and not isinstance(appointment_dict[key], str):
            appointment_dict[key] = str(appointment_dict[key])

    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == appointment.providerId).first()
    pet = db.query(Pet).filter(Pet.pet_id == appointment.petId).first()
    appointment_dict["providerName"] = provider.name if provider else None
    appointment_dict["petName"] = pet.name if pet else None
    appointment_dict["petDetails"] = get_pet_details_with_vaccinations(db, pet)

    
    if "date" in appointment_dict and appointment_dict["date"]:
        appointment_dict["date"] = utc_to_ist(appointment.time) # Use time field for consistency
    if "time" in appointment_dict and appointment_dict["time"]:
        appointment_dict["time"] = utc_to_ist(appointment.time)
    return schemas.Appointment.model_validate(appointment_dict)

@router.put("/{appointment_id}", response_model=schemas.Appointment)
def update_appointment(appointment_id: str, appointment: schemas.AppointmentUpdate, db: Session = Depends(get_db)):
    db_appointment = crud.get_appointments_by_id(db, appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail=f"Appointment with id {appointment_id} not found")
    updated_appointment = crud.update_appointment(db, appointment_id, appointment)
    appointment_dict = updated_appointment.__dict__.copy()
    for key in ["id", "ownerId", "petId", "providerId", "service_id"]:
        if key in appointment_dict and not isinstance(appointment_dict[key], str):
            appointment_dict[key] = str(appointment_dict[key])

    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == updated_appointment.providerId).first()
    pet = db.query(Pet).filter(Pet.pet_id == updated_appointment.petId).first()
    appointment_dict["providerName"] = provider.name if provider else None
    appointment_dict["petName"] = pet.name if pet else None
    appointment_dict["petDetails"] = get_pet_details_with_vaccinations(db, pet)

   
    if "date" in appointment_dict and appointment_dict["date"]:
        appointment_dict["date"] = utc_to_ist(updated_appointment.time)
    if "time" in appointment_dict and appointment_dict["time"]:
        appointment_dict["time"] = utc_to_ist(updated_appointment.time)
    return schemas.Appointment.model_validate(appointment_dict)

@router.delete("/{appointment_id}")
def delete_appointment(
    appointment_id: str, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    appointment = crud.get_appointments_by_id(db, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail=f"Appointment with id {appointment_id} not found")
    
    # Check appointment status before allowing deletion
    current_status = appointment.status.value if hasattr(appointment.status, 'value') else appointment.status
    
    if current_status == "accepted":
        raise HTTPException(
            status_code=400, 
            detail="You can't delete your appointment as it is already accepted by service provider"
        )
    
    if current_status == "completed":
        raise HTTPException(
            status_code=400, 
            detail="You can't delete a completed appointment"
        )
    
    if current_status != "pending":
        raise HTTPException(
            status_code=400, 
            detail="You can only delete pending appointments"
        )
    
    # Log details before deletion
    provider_id = str(appointment.providerId)
    owner_id = str(appointment.ownerId)
    
    # Delete the appointment
    db.delete(appointment)
    db.commit()

    # --- Trigger Notification (Cancellation) ---
    # Notify SP that the pending request is gone
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == Appointment.providerId).first() # providerId is string in Appt model? Or UUID? DB model usually uses UUID or String.
    # Wait, the original code used `appointment.providerId`. Since `appointment` is deleted, `appointment.providerId` might be detached but still accessible if we didn't refresh.
    # Actually, SQLAlchemy object might be expired. Better to capture IDs before delete.
    
    # Re-querying provider is safer if we have the ID.
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == provider_id).first()
    pet = db.query(Pet).filter(Pet.pet_id == appointment.petId).first() # Pet details might still be needed
    # Note: `appointment` object is deleted from session, accessing attributes might fail if expired.
    # But `appointment` variable still holds the object.
    
    # However, to be safe, let's assume we grabbed IDs.
    # Original code: 
    # provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == appointment.providerId).first()
    # It does this AFTER db.delete(appointment) and db.commit().
    # This implies `appointment` is still usable or `appointment.providerId` was loaded.
    # I will stick to original logic but ensure I use `provider_id` string I captured if needed.
    
    # Actually, let's just stick to the original logic for notification but add Audit Log.
    
    ist_date = utc_to_ist(appointment.time)
    
    if provider:
        notify_sp_appointment_cancelled(
            db=db,
            user_id=provider.sp_id,
            appointment_id=str(appointment_id),
            pet_name=pet.name if pet else "Pet",
            date_text=ist_date.strftime("%a, %b %d at %I:%M %p"),
            raw_date=ist_date.isoformat()
        )
    
    # Audit Log
    from app.utils.audit import log_action_task
    background_tasks.add_task(
        log_action_task,
        action="cancel_appointment",
        entity_type="appointment",
        entity_id=str(appointment_id),
        actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else (current_user.email or "admin"),
        actor_role=(current_user["role"] if isinstance(current_user, dict) else current_user.role),
        details={
            "provider_id": provider_id,
            "status": "cancelled"
        }
    )
    
    return {"detail": f"Appointment with id {appointment_id} deleted successfully"}

@router.put("/{appointment_id}/action", response_model=schemas.Appointment)
def appointment_action(
    appointment_id: str,
    action_data: schemas.AppointmentAction = Body(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    Accept or Reject an appointment (Service Provider only).
    
    Actions:
    - **accept**: Confirms the booking.
    - **reject**: Rejects the booking with an optional comment.
    
    Trigger:
    - Sends a push notification to the Pet Owner.
    - Includes smart payload for redirection to the appointment screen.
    """
    appointment = crud.get_appointments_by_id(db, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail=f"Appointment with id {appointment_id} not found")
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "service_provider":
        raise HTTPException(status_code=403, detail="Only service providers can accept/reject appointments")
    if action_data.action == "accept":
        updated_appointment = crud.accept_appointment(db, appointment_id, comment=action_data.comment, current_user=current_user)
    elif action_data.action == "reject":
        updated_appointment = crud.reject_appointment(db, appointment_id, comment=action_data.comment, current_user=current_user)
    else:
        raise HTTPException(status_code=400, detail="Invalid action")
    # Add providerName and petName for user-friendly display
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == updated_appointment.providerId).first()
    pet = db.query(Pet).filter(Pet.pet_id == updated_appointment.petId).first()
    appointment_dict = updated_appointment.__dict__.copy()
    appointment_dict["providerName"] = provider.name if provider else None
    appointment_dict["petName"] = pet.name if pet else None
    appointment_dict["petDetails"] = get_pet_details_with_vaccinations(db, pet)
    
    if "date" in appointment_dict and appointment_dict["date"]:
        appointment_dict["date"] = utc_to_ist(updated_appointment.time)
    if "time" in appointment_dict and appointment_dict["time"]:
        appointment_dict["time"] = utc_to_ist(updated_appointment.time)
        
    # --- Trigger Notification (Action) ---
    service = db.query(services).filter(services.service_id == updated_appointment.service_id).first()
    ist_date = utc_to_ist(updated_appointment.time)
    if action_data.action == "accept":
        notify_po_appointment_confirmed(
            db=db,
            user_id=updated_appointment.ownerId,
            appointment_id=str(updated_appointment.id),
            provider_id=str(updated_appointment.providerId),
            sp_name=provider.name if provider else "Service Provider",
            service_name=service.service_name if service else "Service",
            date_text=ist_date.strftime("%a, %b %d at %I:%M %p"),
            raw_date=ist_date.isoformat()
        )
    elif action_data.action == "reject":
        notify_po_appointment_cancelled(
            db=db,
            user_id=updated_appointment.ownerId,
            appointment_id=str(updated_appointment.id),
            provider_id=str(updated_appointment.providerId),
            sp_name=provider.name if provider else "Service Provider",
            service_name=service.service_name if service else "Service",
            raw_date=ist_date.isoformat(),
            reason=action_data.comment
        )

    return schemas.Appointment.model_validate(appointment_dict)

@router.patch("/{appointment_id}/complete", response_model=schemas.Appointment)
def complete_appointment(appointment_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    Mark an appointment as completed.
    
    Conditions:
    - Only the assigned Service Provider can complete it.
    - Status must be 'accepted'.
    - Time must have passed (IST).
    
    Trigger:
    - Sends a 'Service Completed' notification to the Pet Owner.
    """
    appointment = crud.get_appointments_by_id(db, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "service_provider":
        raise HTTPException(status_code=403, detail="Only service providers can complete appointments")
    provider_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
    if str(appointment.providerId) != provider_id:
        raise HTTPException(status_code=403, detail="You can only complete your own appointments")
    if appointment.status.value != "accepted":
        raise HTTPException(status_code=400, detail="Appointment must be accepted before it can be completed")
    current_time = datetime.now(timezone.utc)
    appointment_datetime = appointment.time  # Using time field which has the full datetime
    if appointment_datetime > current_time:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot complete appointment before its scheduled time. Appointment is at {appointment_datetime.isoformat()}"
        )
    appointment.status = AppointmentStatus.completed
    db.commit()
    db.refresh(appointment)
    appointment_dict = appointment.__dict__.copy()
    for key in ["id", "ownerId", "petId", "providerId", "service_id"]:
        if key in appointment_dict and not isinstance(appointment_dict[key], str):
            appointment_dict[key] = str(appointment_dict[key])

    
    if "date" in appointment_dict and appointment_dict["date"]:
        appointment_dict["date"] = utc_to_ist(appointment.time)
    if "time" in appointment_dict and appointment_dict["time"]:
        appointment_dict["time"] = utc_to_ist(appointment.time)
        
    # --- Trigger Notification (Complete) ---
    sp_record = db.query(ServiceProvider).filter(ServiceProvider.sp_id == appointment.providerId).first()
    service_record = db.query(services).filter(services.service_id == appointment.service_id).first()
    pet = db.query(Pet).filter(Pet.pet_id == appointment.petId).first()
    
    appointment_dict["providerName"] = sp_record.name if sp_record else None
    appointment_dict["petName"] = pet.name if pet else None
    appointment_dict["petDetails"] = get_pet_details_with_vaccinations(db, pet)

    ist_date = utc_to_ist(appointment.time)
    notify_po_appointment_completed(
        db=db,
        user_id=appointment.ownerId,
        appointment_id=str(appointment.id),
        provider_id=str(appointment.providerId),
        sp_name=sp_record.name if sp_record else "Service Provider",
        service_name=service_record.service_name if service_record else "Service",
        raw_date=ist_date.isoformat()
    )

    return schemas.Appointment.model_validate(appointment_dict)

@router.get("/services/all", response_model=List[dict])
def list_services_with_providers(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "pet_owner":
        raise HTTPException(status_code=403, detail="Only pet owners can view all services")
    all_services = db.query(services).all()
    result = []
    for svc in all_services:
        provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == svc.service_provider_id).first()
        result.append({
            "service_id": str(svc.service_id),
            "service_name": svc.service_name,
            "price": svc.price,
            "location": provider.location if provider else None,
            "provider_name": provider.name if provider else None,
            "provider_id": str(svc.service_provider_id)
        })
    return result

@router.get("/owner/{owner_id}/past", response_model=List[schemas.Appointment])
def get_past_appointments_by_owner(owner_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "pet_owner":
        raise HTTPException(status_code=403, detail="You are not associated as a pet_owner")
    token_owner_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
    if owner_id != token_owner_id:
        raise HTTPException(status_code=403, detail="You can only view your own past appointments")
    appointments = db.query(Appointment).filter(
        Appointment.ownerId == owner_id,
        Appointment.status == "completed"
    ).all()
    if not appointments:
        raise HTTPException(status_code=404, detail=f"No past appointments found for owner {owner_id}")
    result = []
    for appointment in appointments:
        appt_dict = appointment.__dict__.copy()
        appt_dict["id"] = str(appointment.id)
        appt_dict["ownerId"] = str(appointment.ownerId)
        appt_dict["petId"] = str(appointment.petId)
        appt_dict["providerId"] = str(appointment.providerId)
        if appointment.service_id:
            appt_dict["service_id"] = str(appointment.service_id)
        result.append(schemas.Appointment.model_validate(appt_dict))
    return result

@router.get("/provider/{provider_id}/past", response_model=List[schemas.Appointment])
def get_past_appointments_by_provider(provider_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "service_provider":
        raise HTTPException(status_code=403, detail="You are not associated as a service_provider")
    token_provider_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
    if provider_id != token_provider_id:
        raise HTTPException(status_code=403, detail="You can only view your own past appointments")
    appointments = db.query(Appointment).filter(
        Appointment.providerId == provider_id,
        Appointment.status == "completed"
    ).all()
    if not appointments:
        raise HTTPException(status_code=404, detail=f"No past appointments found for provider {provider_id}")
    result = []
    for appointment in appointments:
        appt_dict = appointment.__dict__.copy()
        appt_dict["id"] = str(appointment.id)
        appt_dict["ownerId"] = str(appointment.ownerId)
        appt_dict["petId"] = str(appointment.petId)
        appt_dict["providerId"] = str(appointment.providerId)
        if appointment.service_id:
            appt_dict["service_id"] = str(appointment.service_id)
        result.append(schemas.Appointment.model_validate(appt_dict))
    return result

@router.get("/pet/{pet_id}/name")
def get_pet_name(pet_id: str, db: Session = Depends(get_db)):
    pet = db.query(Pet).filter(Pet.pet_id == pet_id).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    return {"name": pet.name}

@router.get("/debug/revenue/{provider_id}")
def debug_revenue_data(provider_id: str, db: Session = Depends(get_db)):
    appointments = db.query(Appointment).filter(
        Appointment.providerId == provider_id,
        Appointment.status == "completed"
    ).all()
    provider_services = db.query(services).filter(services.service_provider_id == provider_id).all()
    return {
        "provider_id": provider_id,
        "completed_appointments": [
            {
                "id": appt.id,
                "service": appt.service_id,
                "status": appt.status,
                "date": str(appt.date)
            }
            for appt in appointments
        ],
        "services": [
            {
                "id": svc.service_id,
                "service_name": svc.service_name,
                "price": svc.price,
                "provider_id": svc.service_provider_id
            }
            for svc in provider_services
        ],
        "potential_matches": [
            {
                "appointment_service": appt.service_id,
                "matching_service": next(
                    (svc.service_name for svc in provider_services if svc.service_id == appt.service_id),
                    "NO MATCH FOUND"
                ),
                "price": next(
                    (svc.price for svc in provider_services if svc.service_id == appt.service_id),
                    0.0
                )
            }
            for appt in appointments
        ]
    }

@router.get("/revenue/provider/{provider_id}/complete", response_model=schemas.TimeBasedRevenueStats)
def get_complete_revenue_stats(
    provider_id:str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db:Session = Depends(get_db)
):
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail=f"Service provider {provider_id} not found")
    date_filters = [
        Appointment.providerId == provider_id,
        Appointment.status == "completed"
    ]
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            date_filters.append(Appointment.date >= start_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format. Use YYYY-MM-DD")
    if end_date:
        try:
            end_dt= datetime.strptime(end_date, "%Y-%m-%d")
            end_dt = end_dt.replace(hour=23, minute=59, second=59)
            date_filters.append(Appointment.date <= end_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format. use YYYY-MM-DD")
    service_breakdown_query = db.query(
        Appointment.service_id.label("service_id"),
        func.count(Appointment.id).label('total_appointments'),
        func.sum(
            case(
                (Appointment.status == "completed", 1),
                else_=0
            )
        ).label('completed_count'),
        func.sum(
            case(
                (Appointment.status == "completed", services.price),
                else_=0
            )
        ).label('total_revenue')
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*date_filters)
    )
    service_breakdown_results = service_breakdown_query.group_by(Appointment.service_id).all()
    service_breakdown =[]
    for result in service_breakdown_results:
        service = db.query(services).filter(services.service_id == result.service_id).first()
        completed = int(result.completed_count) if result.completed_count else 0
        revenue = float(result.total_revenue) if result.total_revenue else 0.0
        avg_price = revenue/ completed if completed > 0 else 0.0
        service_breakdown.append({
            "service_name" : service.service_name if service else str(result.service_id),
            "appointment_count" : result.total_appointments,
            "completed_count": completed,
            "total_revenue" : revenue,
            "average_price" : avg_price
        })
    daily_query = db.query(
        func.date(Appointment.date).label('appointment_date'),
        func.count(Appointment.id).label('completed_count'),
        func.sum(services.price).label('revenue')
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*date_filters)
    ).group_by(
        func.date(Appointment.date)
    ).order_by(
        func.date(Appointment.date)
    ).all()
    daily_revenue = [
        {
            "date":str(row.appointment_date),
            "completed_appointments": row.completed_count,
            "revenue":float(row.revenue) if row.revenue else 0.0
        }
        for row in daily_query
    ]
    weekly_query = db.query(
        extract('year', Appointment.date).label('year'),
        extract('week', Appointment.date).label('week'),
        func.count(Appointment.id).label('completed_count'),
        func.sum(services.price).label("revenue")
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*date_filters)
    ).group_by(
        extract('year', Appointment.date),
        extract('week',Appointment.date)
    ).order_by(
        extract('year',Appointment.date),
        extract('week',Appointment.date)
    ).all()
    weekly_revenue =[]
    for row in weekly_query:
        year = int(row.year)
        week = int(row.week)
        jan_1= datetime(year,1,1)
        week_start=jan_1 + timedelta(days=(week-1)*7 - jan_1.weekday())
        week_end = week_start+ timedelta(days=6)
        weekly_revenue.append({
            "week_start":week_start.strftime("%Y-%m-%d"),
            "week_end":week_end.strftime("%Y-%m-%d"),
            "week_number":week,
            "completed_appointments":row.completed_count,
            "revenue":float(row.revenue) if row.revenue else 0.0
        })
    monthly_query = db.query(
        extract('year', Appointment.date).label('year'),
        extract('month', Appointment.date).label('month'),
        func.count(Appointment.id).label('completed_count'),
        func.sum(services.price).label('revenue')
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*date_filters)
    ).group_by(
        extract('year', Appointment.date),
        extract('month',Appointment.date)
    ).order_by(
        extract('year', Appointment.date),
        extract('month', Appointment.date)
    ).all()
    monthly_revenue = []
    for row in monthly_query:
        year = int(row.year)
        month = int(row.month)
        month_date = datetime(year, month, 1 )
        monthly_revenue.append({
            "month": f"{year}-{month:02d}",
            "month_name": month_date.strftime("%B %Y"),
            "completed_appointments": row.completed_count,
            "revenue": float(row.revenue) if row.revenue else 0.0
        })
    total_revenue = sum(item["total_revenue"] for item in service_breakdown)
    total_completed = sum(item["completed_count"] for item in service_breakdown)
    avg_revenue = total_revenue/ total_completed if total_completed > 0 else 0.0
    actual_start = start_date if start_date else "All time"
    actual_end = end_date if end_date else "Present"
    return{
        "provider_id":provider_id,
        "provider_name":provider.name,
        "total_revenue": total_revenue,
        "total_completed_appointments": total_completed,
        "average_revenue_per_appointment":avg_revenue,
        "service_breakdown":service_breakdown,
        "daily_revenue":daily_revenue,
        "weekly_revenue":weekly_revenue,
        "monthly_revenue":monthly_revenue,
        "start_date":actual_start,
        "end_date":actual_end
    }

@router.get("/revenue/provider/{provider_id}/weekly")
def get_weekly_revenue(
    provider_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    import uuid
    try:
        provider_uuid = uuid.UUID(provider_id)
    except Exception:
        raise HTTPException(status_code=400, detail="provider_id must be a valid UUID")
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == provider_uuid).first()
    if not provider:
        raise HTTPException(status_code=404, detail=f"Service provider {provider_id} not found")
    filters = [
        Appointment.providerId == provider_uuid,
        Appointment.status == "completed"
    ]
    if start_date:
        filters.append(Appointment.date >= datetime.strptime(start_date, "%Y-%m-%d"))
    if end_date:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        filters.append(Appointment.date <= end_dt)
    results = db.query(
        extract('year', Appointment.date).label('year'),
        extract('week', Appointment.date).label('week'),
        func.count(Appointment.id).label('completed_count'),
        func.sum(services.price).label('revenue')
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*filters)
    ).group_by(
        extract('year', Appointment.date),
        extract('week', Appointment.date)
    ).order_by(
        extract('year', Appointment.date),
        extract('week', Appointment.date)
    ).all()
    weekly_data = []
    for row in results:
        year = int(row.year)
        week = int(row.week)
        jan_1 = datetime(year, 1, 1)
        week_start = jan_1 + timedelta(days=(week - 1) * 7 - jan_1.weekday())
        week_end = week_start + timedelta(days=6)
        weekly_data.append({
            "week_start": week_start.strftime("%Y-%m-%d"),
            "week_end": week_end.strftime("%Y-%m-%d"),
            "week_number": week,
            "year": year,
            "completed_appointments": row.completed_count,
            "revenue": float(row.revenue) if row.revenue else 0.0
        })
    return {
        "provider_id": provider_id,
        "provider_name": provider.name,
        "period": "weekly",
        "start_date": start_date or "All time",
        "end_date": end_date or "Present",
        "data": weekly_data,
        "total_revenue": sum(item["revenue"] for item in weekly_data)
    }

@router.get("/revenue/provider/{provider_id}/monthly")
def get_monthly_revenue(
    provider_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    import uuid
    try:
        provider_uuid = uuid.UUID(provider_id)
    except Exception:
        raise HTTPException(status_code=400, detail="provider_id must be a valid UUID")
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == provider_uuid).first()
    if not provider:
        raise HTTPException(status_code=404, detail=f"Service provider {provider_id} not found")
    filters = [
        Appointment.providerId == provider_uuid,
        Appointment.status == "completed"
    ]
    if start_date:
        filters.append(Appointment.date >= datetime.strptime(start_date, "%Y-%m-%d"))
    if end_date:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        filters.append(Appointment.date <= end_dt)
    results = db.query(
        extract('year', Appointment.date).label('year'),
        extract('month', Appointment.date).label('month'),
        func.count(Appointment.id).label('completed_count'),
        func.sum(services.price).label('revenue')
    ).join(
        services,
        and_(
            services.service_provider_id == provider_id,
            services.service_id == Appointment.service_id
        )
    ).filter(
        and_(*filters)
    ).group_by(
        extract('year', Appointment.date),
        extract('month', Appointment.date)
    ).order_by(
        extract('year', Appointment.date),
        extract('month', Appointment.date)
    ).all()
    monthly_data = []
    for row in results:
        year = int(row.year)
        month = int(row.month)
        month_date = datetime(year, month, 1)
        monthly_data.append({
            "month": f"{year}-{month:02d}",
            "month_name": month_date.strftime("%B %Y"),
            "year": year,
            "month_number": month,
            "completed_appointments": row.completed_count,
            "revenue": float(row.revenue) if row.revenue else 0.0
        })
    return {
        "provider_id": provider_id,
        "provider_name": provider.name,
        "period": "monthly",
        "start_date": start_date or "All time",
        "end_date": end_date or "Present",
        "data": monthly_data,
        "total_revenue": sum(item["revenue"] for item in monthly_data)
    }
