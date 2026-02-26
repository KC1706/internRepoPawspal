from sqlalchemy import Column, String, DateTime, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.config.database import Base
import uuid

class Review(Base):
    __tablename__ = "reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id"), nullable=False, unique=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=False)
    provider_id = Column(UUID(as_uuid=True), ForeignKey("service_providers.sp_id"), nullable=False)
    
    rating = Column(Integer, nullable=False)
    review = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    appointment = relationship("Appointment", backref="review")
    owner = relationship("UsersRegistration", foreign_keys=[owner_id])
    provider = relationship("ServiceProvider", foreign_keys=[provider_id])
