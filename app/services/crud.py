from sqlalchemy.orm import Session
from uuid import UUID, uuid4
from sqlalchemy.exc import SQLAlchemyError
from . import models, schemas
from app.appointments.models import Appointment, AppointmentStatus

# -----------------------------
# GET Service by UUID
# -----------------------------
def get_service_by_id(db: Session, service_id: UUID):
    try:
        return db.query(models.Service).filter(models.Service.service_id == service_id).first()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# GET Services by Service Provider
# -----------------------------
def get_services_by_provider(db: Session, service_provider_id: UUID):
    try:
        return db.query(models.Service).filter(models.Service.service_provider_id == service_provider_id).all()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# GET All Services
# -----------------------------
def get_all_services(db: Session):
    try:
        return db.query(models.Service).all()
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# CREATE Service
# -----------------------------
def create_service(db: Session, service: schemas.ServiceCreate, service_provider_id: str):
    try:
        service_data = service.model_dump()
        service_data["service_id"] = str(uuid4())
        service_data["service_provider_id"] = service_provider_id
        service_obj = models.Service(**service_data)
        db.add(service_obj)
        db.commit()
        db.refresh(service_obj)
        return service_obj
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# UPDATE Service
# -----------------------------
def update_service(db: Session, service_id: UUID, service: schemas.ServiceUpdate):
    try:
        db_service = db.query(models.Service).filter(models.Service.service_id == service_id).first()
        if not db_service:
            return None

        update_data = service.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if hasattr(db_service, key):
                setattr(db_service, key, value)

        db.commit()
        db.refresh(db_service)
        return db_service
    except SQLAlchemyError as e:
        db.rollback()
        raise e

# -----------------------------
# DELETE Service
# -----------------------------
def delete_service(db: Session, service_id: UUID):
    try:
        service = db.query(models.Service).filter(models.Service.service_id == service_id).first()
        if not service:
            return False
        # Check if all related appointments are completed or rejected
        active_appointments = db.query(Appointment).filter(
            Appointment.service_id == service_id,
            Appointment.status.notin_([AppointmentStatus.completed, AppointmentStatus.rejected])
        ).count()
        if active_appointments > 0:
            raise ValueError("Cannot delete service: there are active appointments (pending/accepted/scheduled) for this service.")
        db.delete(service)
        db.commit()
        return True
    except SQLAlchemyError as e:
        db.rollback()
        raise e
