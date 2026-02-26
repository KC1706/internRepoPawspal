from sqlalchemy.orm import Session
from . import models, schemas
from uuid import UUID
from typing import Optional
from fastapi import HTTPException
from app.pet_owners.models import PetOwner
from app.service_providers.models import ServiceProvider
from app.authentication.models import UsersRegistration
from app.services.models import Service
from app.utils.timezone import ist_to_utc, utc_to_ist
from app.utils.timezone import ist_to_utc
# --- Appointment CRUD ---
def create_appointment(db: Session, appointment: schemas.AppointmentCreate, current_user=None):
    # Only pet_owner can create appointments
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
    if role != "pet_owner":
        raise HTTPException(status_code=403, detail="Only pet owners can create appointments")
    
    # Extract owner_id from token
    owner_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
    
    # Find pet using owner_id (from token) + pet_name (from request)
    # This uses the unique constraint (owner_id, name)
    pet = db.query(PetOwner).filter(
        PetOwner.owner_id == owner_id,
        PetOwner.name == appointment.pet_name
    ).first()
    if not pet:
        raise HTTPException(status_code=404, detail=f"Pet '{appointment.pet_name}' not found for this owner")
    
    # Validate service_id is not empty and is a valid UUID
    if not appointment.service_id or appointment.service_id.strip() == "":
        raise HTTPException(status_code=400, detail="Service ID is required and cannot be empty.")
    try:
        _ = UUID(appointment.service_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Service ID must be a valid UUID.")
    service = db.query(Service).filter(Service.service_id == appointment.service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Verify the provider exists and is active
    provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == service.service_provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Service provider not found")
    
    # Prevent duplicate appointments for the same pet at the same time
    existing_appointment = db.query(models.Appointment).filter(
        models.Appointment.petId == str(pet.pet_id),
        models.Appointment.time == appointment.time
    ).first()
    if existing_appointment:
        raise HTTPException(status_code=400, detail="An appointment for this pet at the specified time already exists.")

    
    db_appointment = models.Appointment(
        ownerId=owner_id,
        petId=str(pet.pet_id),
        providerId=str(service.service_provider_id),
        service_id=appointment.service_id,
        date=ist_to_utc(appointment.date) if appointment.date else None,
        time=ist_to_utc(appointment.time) if appointment.time else None,
        notes=appointment.notes,
        status="pending"
    )
    db.add(db_appointment)
    db.commit()
    db.refresh(db_appointment)

    # Convert UUIDs to strings for response
    db_appointment.id = str(db_appointment.id)
    db_appointment.ownerId = str(db_appointment.ownerId)
    db_appointment.petId = str(db_appointment.petId)
    db_appointment.providerId = str(db_appointment.providerId)
    db_appointment.service_id = str(db_appointment.service_id)

    return db_appointment

def get_appointments_by_provider(db: Session, provider_id: str, current_user=None):
    # Only service_provider can view their own appointments
    if current_user:
        role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
        user_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
        if role != "service_provider" or user_id != str(provider_id):
            raise HTTPException(status_code=403, detail="Access denied: can only view your own appointments.")
    return db.query(models.Appointment).filter(models.Appointment.providerId == provider_id).all()
    

def get_appointments_by_owner(db: Session, owner_id: str, current_user=None):
    # Only pet_owner can view their own appointments
    if current_user:
        role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
        user_id = str(current_user["user_id"]) if isinstance(current_user, dict) else str(getattr(current_user, "user_id", ""))
        if role != "pet_owner" or user_id != str(owner_id):
            raise HTTPException(status_code=403, detail="Access denied: can only view your own appointments.")
    return db.query(models.Appointment).filter(models.Appointment.ownerId == owner_id).all()

def get_appointments_by_id(db: Session, appointment_id: str):
    return db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()

def update_appointment(db: Session, appointment_id: str, appointment: schemas.AppointmentCreate):
    db_appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if db_appointment:
        if db_appointment.status == models.AppointmentStatus.accepted:
            raise HTTPException(status_code=403, detail="Cannot update an accepted appointment.")
        update_data = appointment.model_dump(exclude_unset=True)
        if "date" in update_data and update_data["date"] is not None:
            update_data["date"] = ist_to_utc(update_data["date"])
        if "time" in update_data and update_data["time"] is not None:
            update_data["time"] = ist_to_utc(update_data["time"])
        for key, value in update_data.items():
            if value is not None:
                setattr(db_appointment, key, value)
        # Update the updated_at field
        from datetime import datetime, timezone
        db_appointment.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(db_appointment)
        # Convert UTC to IST for response
        if db_appointment.date:
            db_appointment.date = utc_to_ist(db_appointment.date)
        if db_appointment.time:
            db_appointment.time = utc_to_ist(db_appointment.time)
        return db_appointment
    return None

def delete_appointment(db: Session, appointment_id: str):
    db_appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not db_appointment:
        return None
    # Only allow deletion if appointment is not accepted
    if db_appointment.status == models.AppointmentStatus.accepted:
        raise HTTPException(status_code=403, detail="Cannot delete an accepted appointment.")
    db.delete(db_appointment)
    db.commit()
    return {"detail": f"Appointment with id {appointment_id} deleted successfully"}

def accept_appointment(db: Session, appointment_id: str, comment: Optional[str] = None, current_user=None):
    # Only service_provider can accept appointments
    if current_user:
        role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
        if role != "service_provider":
            raise HTTPException(status_code=403, detail="Only service providers can accept appointments")
    appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appointment.status = models.AppointmentStatus.accepted
    if comment:
        appointment.comment = comment
    db.commit()
    db.refresh(appointment)
    
    # Convert UUIDs to strings for response
    appointment.id = str(appointment.id)
    appointment.ownerId = str(appointment.ownerId)
    appointment.petId = str(appointment.petId)
    appointment.providerId = str(appointment.providerId)
    appointment.service_id = str(appointment.service_id)
    
    # Convert UTC to IST for response
    from app.utils.timezone import utc_to_ist
    if appointment.date:
        appointment.date = utc_to_ist(appointment.date)
    if appointment.time:
        appointment.time = utc_to_ist(appointment.time)
    
    return appointment

def reject_appointment(db: Session, appointment_id: str, comment: Optional[str] = None, current_user=None):
    # Only service_provider can reject appointments
    if current_user:
        role = current_user["role"] if isinstance(current_user, dict) else getattr(current_user, "role", None)
        if role != "service_provider":
            raise HTTPException(status_code=403, detail="Only service providers can reject appointments")
    appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appointment.status = models.AppointmentStatus.rejected
    if comment:
        appointment.comment = comment
    db.commit()
    db.refresh(appointment)
    
    # Convert UUIDs to strings for response
    appointment.id = str(appointment.id)
    appointment.ownerId = str(appointment.ownerId)
    appointment.petId = str(appointment.petId)
    appointment.providerId = str(appointment.providerId)
    appointment.service_id = str(appointment.service_id)
    
    # Convert UTC to IST for response
    from app.utils.timezone import utc_to_ist
    if appointment.date:
        appointment.date = utc_to_ist(appointment.date)
    if appointment.time:
        appointment.time = utc_to_ist(appointment.time)
    
    return appointment
