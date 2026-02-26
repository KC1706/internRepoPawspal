import uuid
from sqlalchemy import (
    Column,
    String,
    Boolean,
    DateTime
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.config.database import Base


class UsersRegistration(Base):
    __tablename__ = "users_registration"


    user_id = Column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4,index=True)
    name = Column(String(100), nullable=True)
    email = Column(String(255),unique=True,nullable=False,index=True)
    mobile = Column(String(20),unique=True,nullable=True)
    role = Column(String(20),nullable=False,index=True)
    city = Column(String(255), nullable=True)
    profile_image_path = Column(String(500), nullable=True)
    fcm_token = Column(String(500), nullable=True)  # Firebase Cloud Messaging token for push notifications
    is_verified = Column(Boolean,default=True,nullable=False)
    is_active = Column(Boolean,default=True,nullable=False)
    created_at = Column(DateTime(timezone=True),server_default=func.now(),nullable=False)
    updated_at = Column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now(),nullable=False)

    
    def __repr__(self):
        return f"<UsersRegistration user_id={self.user_id} email={self.email} role={self.role}>"


class JWTBlacklist(Base):
    __tablename__ = "jwt_blacklist"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    token = Column(String(500), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    user_id = Column(UUID(as_uuid=True), index=True, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<JWTBlacklist token={self.token} user_id={self.user_id}>"


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    token = Column(String(500), unique=True, nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<RefreshToken user_id={self.user_id} revoked={self.revoked}>"
