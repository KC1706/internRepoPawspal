from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import List, Optional

class MessageResponse(BaseModel):
    id: UUID
    room_id: UUID
    sender_id: UUID
    content: Optional[str] = None
    image_url: Optional[str] = None
    sender_name: str
    sender_image: Optional[str] = None
    is_seen: bool
    is_edited: bool
    is_deleted: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ParticipantOut(BaseModel):
    user_id: UUID
    name: str
    image: Optional[str] = None
    unread_count: int

    model_config = ConfigDict(from_attributes=True)

class ChatRoomResponse(BaseModel):
    id: UUID
    name: Optional[str] = None
    is_group: bool
    last_message: Optional[MessageResponse] = None
    participants: List[ParticipantOut]
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class CreateRoomRequest(BaseModel):
    participant_ids: List[UUID]
    name: Optional[str] = None
    is_group: bool = False

class SendMessageRequest(BaseModel):
    content: Optional[str] = None
    image_url: Optional[str] = None
