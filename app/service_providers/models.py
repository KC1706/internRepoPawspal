from sqlalchemy import Column, String, Integer, ForeignKey, Float, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from app.config.database import Base

class ServiceProvider(Base):
    __tablename__ = "service_providers"

    sp_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), primary_key=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(255))
    description = Column(String(500))
    experience = Column(Integer)
    profile_image_path = Column(String(500), nullable=True)
    clinic_name = Column(String(255))
    clinic_image_path = Column(String(500), nullable=True)
    location = Column(String(255))
    speciality = Column(String(255))
    status = Column(String(50), nullable=False, default='pending')
    latitude = Column(String(50))
    longitude = Column(String(50))
    average_rating = Column(Float, default=0.0, index=True)
    total_reviews = Column(Integer, default=0, index=True)

    # Relationships
    services = relationship("Service", back_populates="service_provider")

    __table_args__ = (
        Index('idx_sp_lat_long', 'latitude', 'longitude'),
    )