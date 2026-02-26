from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List

from app.config.database import get_db
from app.core.dependencies import require_role
from app.contact import crud, schemas
from app.utils.notifications import send_admin_notification_task

router = APIRouter(tags=["Contact Us"])

@router.post("/api/contact", response_model=dict, status_code=status.HTTP_200_OK)
def create_contact_message(
    contact: schemas.ContactCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Public endpoint to send a contact message.
    """
    try:
        new_msg = crud.create_contact(db=db, contact=contact)
        
        # Notify Admins (Background)
        background_tasks.add_task(
            send_admin_notification_task,
            title="📩 New Contact Message",
            body=f"New message from {contact.name}: {contact.subject}",
            data={"contact_id": str(new_msg.id), "screen": "admin_contact_list", "type": "new_contact"}
        )
        
        return {"message": "Your message has been sent successfully."}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while sending the message: {str(e)}"
        )

@router.get("/api/admin/contact", response_model=schemas.ContactListResponse)
def read_all_contact_messages(
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin endpoint to get all contact messages.
    """
    try:
        contacts = crud.get_all_contacts(db=db)
        return {"data": contacts}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch contact messages: {str(e)}"
        )

@router.patch("/api/admin/contact/{id}", response_model=dict)
def reply_or_update_contact_message(
    id: UUID,
    update_data: schemas.ContactUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Admin endpoint to reply or update contact message status.
    """
    try:
        contact = crud.update_contact_response(db=db, contact_id=id, update_data=update_data)
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact message not found")
        
        return {"message": "Response recorded successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update contact message: {str(e)}"
        )
