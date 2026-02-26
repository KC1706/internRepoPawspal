from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from app.config.database import get_db
from app.core.dependencies import get_current_user
from app.chat import models, schemas
from app.authentication.models import UsersRegistration
from app.chat.socket_service import sio

router = APIRouter(prefix="/chat", tags=["Global Community Chat"])

GLOBAL_ROOM_NAME = "PawsPal Community 🌍"

def get_or_create_global_room(db: Session):
    """Singleton pattern to ensure only one global room exists."""
    room = db.query(models.ChatRoom).filter(models.ChatRoom.name == GLOBAL_ROOM_NAME).first()
    if not room:
        room = models.ChatRoom(
            name=GLOBAL_ROOM_NAME,
            is_group=True
        )
        db.add(room)
        db.commit()
        db.refresh(room)
    return room

@router.get(
    "/search/users", 
    response_model=List[schemas.ParticipantOut],
    responses={401: {"description": "Unauthorized"}}
)
def search_chat_users(
    query: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    🔍 **Search Community Users**
    
    Find other pet owners to interact with.
    
    - **Fast Search**: Case-insensitive ILIKE search on names and emails.
    - **Filtered**: Automatically excludes the current user and non-pet-owner accounts.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    
    users = db.query(UsersRegistration).filter(
        UsersRegistration.user_id != user_id,
        UsersRegistration.role == "pet_owner",
        or_(
            UsersRegistration.name.ilike(f"%{query}%"),
            UsersRegistration.email.ilike(f"%{query}%")
        )
    ).limit(20).all()
    
    return [schemas.ParticipantOut(
        user_id=u.user_id,
        name=u.name,
        image=u.profile_image_path,
        unread_count=0
    ) for u in users]

@router.get(
    "/global", 
    response_model=schemas.ChatRoomResponse,
    responses={500: {"description": "Database Error"}}
)
def get_global_chat_metadata(
    db: Session = Depends(get_db)
):
    """
    🌐 **Get Global Chat Room Metadata**
    
    Returns basic information about the one-and-only global community room.
    
    - **Optimization**: No auth required for metadata fetch.
    - **Performance**: Returns an empty participant list to avoid loading 1000s of users.
    """
    try:
        room = get_or_create_global_room(db)
        return schemas.ChatRoomResponse(
            id=room.id,
            name=room.name,
            is_group=True,
            participants=[], 
            updated_at=room.updated_at
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Global Room Error: {str(e)}"
        )

@router.get(
    "/messages", 
    response_model=List[schemas.MessageResponse],
    responses={500: {"description": "Fetch Error"}}
)
def get_global_messages(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """
    📜 **Get Global History Feed**
    
    Fetches the latest message history for the community.
    
    - **Peak Performance**: Uses a single SQL JOIN to fetch messages and sender profiles together.
    - **Auto-Auth**: No strict token required for loading the feed (Fastest initial load).
    - **Pagination**: Supports standard `skip` and `limit`.
    """
    try:
        room = get_or_create_global_room(db)
        
        results = db.query(models.ChatMessage, UsersRegistration)\
            .join(UsersRegistration, models.ChatMessage.sender_id == UsersRegistration.user_id)\
            .filter(models.ChatMessage.room_id == room.id)\
            .order_by(desc(models.ChatMessage.created_at))\
            .offset(skip)\
            .limit(limit)\
            .all()
            
        return [schemas.MessageResponse(
            id=msg.id,
            room_id=msg.room_id,
            sender_id=msg.sender_id,
            content=msg.content,
            image_url=msg.image_url,
            is_seen=msg.is_seen,
            is_edited=msg.is_edited,
            is_deleted=msg.is_deleted,
            created_at=msg.created_at,
            sender_name=user.name,
            sender_image=user.profile_image_path
        ) for msg, user in results]
    except Exception as e:
         raise HTTPException(
            status_code=500, 
            detail=f"Message Fetch Error: {str(e)}"
        )

@router.post(
    "/messages", 
    response_model=schemas.MessageResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Invalid Input (Empty content and image)"},
        401: {"description": "Unauthorized"},
        500: {"description": "Broadcast Failure"}
    }
)
async def create_message(
    body: schemas.SendMessageRequest,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    📨 **Send Message**
    
    Creates a message and broadcasts it in real-time.
    
    - **Hybrid Real-time**: Automatically emits a `new_message` event via Socket.IO.
    - **Enriched**: Returns the message with current sender profile details.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    room = get_or_create_global_room(db)
    
    if not body.content and not body.image_url:
        raise HTTPException(status_code=400, detail="Message must have content or image")

    new_message = models.ChatMessage(
        room_id=room.id,
        sender_id=user_id,
        content=body.content,
        image_url=body.image_url
    )
    db.add(new_message)
    
    room.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(new_message)
    
    sender_user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
    
    message_data = schemas.MessageResponse(
        id=new_message.id,
        room_id=new_message.room_id,
        sender_id=new_message.sender_id,
        content=new_message.content,
        image_url=new_message.image_url,
        is_seen=new_message.is_seen,
        is_edited=new_message.is_edited,
        is_deleted=new_message.is_deleted,
        created_at=new_message.created_at,
        sender_name=sender_user.name if sender_user else "Unknown",
        sender_image=sender_user.profile_image_path if sender_user else None
    )
    
    await sio.emit('new_message', message_data.model_dump(mode='json'), room=str(room.id))

    return message_data

@router.patch(
    "/messages/{message_id}", 
    response_model=schemas.MessageResponse,
    responses={
        403: {"description": "Forbidden (Not your message)"},
        404: {"description": "Not Found"}
    }
)
def edit_message_global(
    message_id: UUID,
    content: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    📝 **Edit Community Message**
    
    Updates the content of an existing message.
    
    - **Security**: Only the original sender can edit their message.
    - **Audit**: Automatically marks the message as `is_edited`.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    
    message = db.query(models.ChatMessage).filter(
        models.ChatMessage.id == message_id,
        models.ChatMessage.sender_id == user_id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Message not found or access denied")
        
    if message.is_deleted:
        raise HTTPException(status_code=400, detail="Cannot edit a deleted message")
        
    message.content = content
    message.is_edited = True
    db.commit()
    db.refresh(message)
    return message

@router.delete(
    "/messages/{message_id}", 
    response_model=schemas.MessageResponse,
    responses={
        403: {"description": "Forbidden (Not your message)"},
        404: {"description": "Not Found"}
    }
)
def delete_message_global(
    message_id: UUID,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    🗑️ **Delete Community Message**
    
    Performs a soft delete on a community message.
    
    - **Privacy**: Replaces content with a "deleted" placeholder.
    - **Security**: Only the original sender can delete their message.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    
    message = db.query(models.ChatMessage).filter(
        models.ChatMessage.id == message_id,
        models.ChatMessage.sender_id == user_id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Message not found or access denied")
        
    message.content = "🚫 This message was deleted"
    message.is_deleted = True
    db.commit()
    db.refresh(message)
    return message
