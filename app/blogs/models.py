from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.config.database import Base

class Blog(Base):
    __tablename__ = "blog"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=True)
    name = Column(String(100), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    author = Column(String(100), nullable=False)
    image = Column(String, nullable=True)
    is_published = Column(Boolean, nullable=False, server_default='false', default=False)
    published_at = Column(DateTime(timezone=True), nullable=True)
    pending_update = Column(JSON, nullable=True)
    pending_delete = Column(Boolean, nullable=False, server_default='false', default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())