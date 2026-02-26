from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.config.database import Base
import uuid
import enum

class AppointmentStatus(enum.Enum):
	pending = "pending"
	accepted = "accepted"
	rejected = "rejected"
	completed = "completed"

class Appointment(Base):
	__tablename__ = "appointments"

	id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
	ownerId = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=False)
	petId = Column(UUID(as_uuid=True), ForeignKey("pet_owner.pet_id", ondelete="CASCADE"), nullable=False)
	providerId = Column(UUID(as_uuid=True), ForeignKey("service_providers.sp_id"), nullable=False)
	service_id = Column(UUID(as_uuid=True), ForeignKey("services.service_id",ondelete="SET NULL"), nullable=False)
	date = Column(DateTime(timezone=True), nullable=False)
	time = Column(DateTime(timezone=True), nullable=False)
	notes = Column(Text)
	status = Column(Enum(AppointmentStatus), nullable=False, default=AppointmentStatus.pending)
	created_at = Column(DateTime(timezone=True), server_default=func.now())

	owner = relationship("UsersRegistration", foreign_keys=[ownerId])
	pet = relationship("PetOwner", foreign_keys=[petId])
	provider = relationship("ServiceProvider", foreign_keys=[providerId])
	service = relationship("Service", foreign_keys=[service_id])

