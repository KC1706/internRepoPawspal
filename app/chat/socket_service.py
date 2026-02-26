import socketio
import logging
from uuid import UUID
from datetime import datetime
from sqlalchemy.orm import Session
from app.config.database import SessionLocal
from app.utils.auth import decode_jwt
from app.authentication.crud import get_user_by_id
from app.chat.models import ChatRoom, ChatMessage, ChatParticipant
from app.authentication.models import UsersRegistration
from app.core.dependencies import ADMIN_UUID, ADMIN_USER

logger = logging.getLogger(__name__)

# Initialize Socket.IO server
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    engineio_logger=True
)

# In-memory mapping of user_id to socket_id for direct signaling if needed
user_sessions = {}

@sio.event
async def connect(sid, environ, auth):
    """
    Handle connection with JWT authentication.
    Automatically joins the Global Community Room.
    """
    if not auth or 'token' not in auth:
        logger.warning(f"Connection attempt without token: {sid}")
        return False

    token = auth['token']
    try:
        payload = decode_jwt(token)
        sub = payload.get("sub") or payload.get("user_id")
        user_id = UUID(sub)
        
        # Store user_id in session
        async with sio.session(sid) as session:
            session['user_id'] = str(user_id)
            
        user_sessions[str(user_id)] = sid
        logger.info(f"User {user_id} connected via socket {sid}")
        
        # 🌍 Auto-Join Global Room Logic
        db = SessionLocal()
        try:
            # We must import this function or replicate logic. 
            # Replicating logic here is safer to avoid circular imports if router imports socket_service
            GLOBAL_ROOM_NAME = "PawsPal Community 🌍"
            room = db.query(ChatRoom).filter(ChatRoom.name == GLOBAL_ROOM_NAME).first()
            if not room:
                room = ChatRoom(name=GLOBAL_ROOM_NAME, is_group=True)
                db.add(room)
                db.commit()
                db.refresh(room)
            
            global_room_id = str(room.id)
            sio.enter_room(sid, global_room_id)
            logger.info(f"User {user_id} auto-joined Global Room {global_room_id}")
            
            # Store global room id in session for easier access
            async with sio.session(sid) as session:
                session['global_room_id'] = global_room_id
                
        finally:
            db.close()
        
    except Exception as e:
        logger.error(f"Socket connection auth failed: {e}")
        return False

@sio.event
async def disconnect(sid):
    async with sio.session(sid) as session:
        user_id = session.get('user_id')
        if user_id and user_id in user_sessions:
            del user_sessions[user_id]
    logger.info(f"Socket {sid} disconnected")

# Deleted 'join_room' event - not needed as we auto-join global

@sio.event
async def send_message(sid, data):
    """Handle sending a message to the Global Room."""
    # room_id is optional now as we default to global
    content = data.get('content')
    image_url = data.get('image_url')
    
    async with sio.session(sid) as session:
        user_id = session.get('user_id')
        room_id = session.get('global_room_id') # Use the auto-joined room
        

    if not room_id:
         # Fallback retry fetch if session missing
         return {"status": "error", "message": "Global room context missing. Reconnect."}

    # Save to database
    db = SessionLocal()
    try:
        # We skip 'ChatParticipant' check for global room - everyone is a participant
        
        new_message = ChatMessage(
            room_id=room_id,
            sender_id=user_id,
            content=content,
            image_url=image_url
        )
        db.add(new_message)
        
        # Fetch Sender Details for immediate UI update
        sender_user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
        sender_name = sender_user.name if sender_user else "Unknown User"
        sender_image = sender_user.profile_image_path if sender_user else None

        # Update room's updated_at
        room = db.query(ChatRoom).filter(ChatRoom.id == room_id).first()
        if room:
            room.updated_at = datetime.utcnow()
            
        # We skip unread counts for Global Chat (performance optimization)
        
        db.commit()
        db.refresh(new_message)
        
        message_data = {
            "id": str(new_message.id),
            "room_id": str(room_id),
            "sender_id": str(user_id),
            "content": content,
            "image_url": image_url,
            "created_at": new_message.created_at.isoformat(),
            # Enriched Fields
            "sender_name": sender_name,
            "sender_image": sender_image
        }
        
        # Broadcast to room members
        await sio.emit('new_message', message_data, room=str(room_id))
        return {"status": "success", "message": message_data}
        
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        db.close()

@sio.event
async def typing(sid, data):
    """Broadcast typing indicator."""
    is_typing = data.get('is_typing', False)
    
    async with sio.session(sid) as session:
        user_id = session.get('user_id')
        room_id = session.get('global_room_id')
        
    if room_id:
        await sio.emit('user_typing', {
            "user_id": user_id,
            "is_typing": is_typing
        }, room=str(room_id), skip_sid=sid)

@sio.event
async def update_message(sid, data):
    """Handle real-time message editing."""
    message_id = data.get('message_id')
    content = data.get('content')
    
    async with sio.session(sid) as session:
        user_id = session.get('user_id')
    
    db = SessionLocal()
    try:
        message = db.query(ChatMessage).filter(
            ChatMessage.id == message_id,
            ChatMessage.sender_id == user_id
        ).first()
        
        if message:
            message.content = content
            message.is_edited = True
            db.commit()
            
            await sio.emit('message_updated', {
                "id": str(message.id),
                "room_id": str(message.room_id),
                "content": content,
                "is_edited": True
            }, room=str(message.room_id))
    finally:
        db.close()

@sio.event
async def unsend_message(sid, data):
    """Handle real-time message deletion."""
    message_id = data.get('message_id')
    
    async with sio.session(sid) as session:
        user_id = session.get('user_id')
    
    db = SessionLocal()
    try:
        message = db.query(ChatMessage).filter(
            ChatMessage.id == message_id,
            ChatMessage.sender_id == user_id
        ).first()
        
        if message:
            message.content = "🚫 This message was deleted"
            message.is_deleted = True
            db.commit()
            
            await sio.emit('message_deleted', {
                "id": str(message.id),
                "room_id": str(message.room_id)
            }, room=str(message.room_id))
    finally:
        db.close()
