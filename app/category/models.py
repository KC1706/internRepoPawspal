from sqlalchemy import Column, String, Boolean, Float, DateTime, Integer
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.config.database import Base
from datetime import datetime

class Category(Base):
    __tablename__ = "categories"

    category_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(String(500), nullable=True)
    image_url = Column(String(500), nullable=True)
    commission_rate = Column(Float, default=0.0)
    average_rating = Column(Float, default=0.0, index=True)
    total_reviews = Column(Integer, default=0, index=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
