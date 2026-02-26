from sqlalchemy import Column, String, Integer, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.config.database import Base

class Service(Base):
    __tablename__ = "services"

    service_id = Column(UUID(as_uuid=True), primary_key=True)
    service_provider_id = Column(UUID(as_uuid=True), ForeignKey("service_providers.sp_id"), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey("categories.category_id"), nullable=True) # made nullable for migration
    service_name = Column(String(255), nullable=False)
    price = Column(Integer, nullable=False)  # Price in Indian Rupees (₹)
    description = Column(String(500))
    service_image_path = Column(String(500), nullable=True)
    duration = Column(Integer, nullable=False)  # Duration in minutes
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    service_provider = relationship("ServiceProvider", back_populates="services")
    category = relationship("Category")
