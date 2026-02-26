from pydantic import BaseModel
from typing import Literal, Optional
from uuid import UUID
from datetime import datetime

class FirebaseLoginRequest(BaseModel):
    # Token comes from Authorization header, but allow supplementing data
    name: Optional[str] = None
    mobile: Optional[str] = None

class FirebaseRegisterRequest(BaseModel):
    role: Literal["pet_owner", "service_provider", "admin", "lab_tech"] = "pet_owner"
    mobile: Optional[str] = None
    name: Optional[str] = None  # Allow explicit name from frontend

class UserResponse(BaseModel):
    user_id: UUID
    name: Optional[str] = None
    email: str
    mobile: Optional[str] = None
    role: str
    is_verified: bool
    is_active: bool
    sign_in_provider: Optional[str] = None
    profile_image_path: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class AdminLogin(BaseModel):
    email: str
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class FCMTokenUpdate(BaseModel):
    fcm_token: str


