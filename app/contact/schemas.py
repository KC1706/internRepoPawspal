from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime
from uuid import UUID
from typing import Optional, List

class ContactBase(BaseModel):
    name: str = Field(..., max_length=255)
    email: EmailStr = Field(..., max_length=255)
    subject: str = Field(..., max_length=255)
    message: str

class ContactCreate(ContactBase):
    pass

class ContactUpdate(BaseModel):
    response: str
    status: str = Field(..., pattern="^(Pending|Resolved|In Progress)$")

class ContactResponse(ContactBase):
    id: UUID
    status: str
    response: Optional[str] = None
    response_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ContactListResponse(BaseModel):
    data: List[ContactResponse]
