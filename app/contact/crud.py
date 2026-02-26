from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.contact.models import ContactMessage
from app.contact.schemas import ContactCreate, ContactUpdate
from datetime import datetime
from zoneinfo import ZoneInfo
from uuid import UUID

IST = ZoneInfo("Asia/Kolkata")

def create_contact(db: Session, contact: ContactCreate) -> ContactMessage:
    db_contact = ContactMessage(
        name=contact.name,
        email=contact.email,
        subject=contact.subject,
        message=contact.message
    )
    db.add(db_contact)
    db.commit()
    db.refresh(db_contact)
    return db_contact

def get_all_contacts(db: Session, skip: int = 0, limit: int = 100) -> list[ContactMessage]:
    return db.query(ContactMessage).order_by(desc(ContactMessage.created_at)).offset(skip).limit(limit).all()

def get_contact_by_id(db: Session, contact_id: UUID) -> ContactMessage | None:
    return db.query(ContactMessage).filter(ContactMessage.id == contact_id).first()

def update_contact_response(db: Session, contact_id: UUID, update_data: ContactUpdate) -> ContactMessage | None:
    db_contact = get_contact_by_id(db, contact_id)
    if not db_contact:
        return None
    
    db_contact.response = update_data.response
    db_contact.status = update_data.status
    db_contact.response_at = datetime.now(IST)
    
    db.commit()
    db.refresh(db_contact)
    return db_contact
