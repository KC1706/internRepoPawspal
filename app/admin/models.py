
from sqlalchemy import Column, String, Float, Enum, DateTime, JSON, func, Integer, Boolean
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from app.config.database import Base
import uuid
import enum

class BillingType(enum.Enum):
	monthly = "monthly"
	annually = "annually"

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id = Column(UUID(as_uuid=True), nullable=True) # Nullable for system actions or deleted users
    actor_email = Column(String(255), nullable=True)
    actor_role = Column(String(50), nullable=True, index=True) 
    action = Column(String(255), nullable=False, index=True) # e.g. "create_pet", "approve_sp"
    entity_type = Column(String(100), nullable=False) # e.g. "pet", "service_provider"
    entity_id = Column(String(255), nullable=True) # UUID or ID as string
    details = Column(JSON, nullable=True) # Stores "pet_name": "Buddy", etc.
    ip_address = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

class Subscription(Base):
	__tablename__ = "subscription"

	id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
	name = Column(String, nullable=False)
	price = Column(Float, nullable=False)
	billing = Column(Enum(BillingType, name="billingtype", create_type=False), nullable=False)
	features = Column(ARRAY(String), nullable=False)

class SliderImage(Base):
    __tablename__ = "slider_images"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    image_key = Column(String(500), nullable=False) # S3 Key
    click_url = Column(String(500), nullable=True) # Optional link
    title = Column(String(200), nullable=True) # Optional overlay text
    order = Column(Integer, default=0, index=True) # Sort order
    is_active = Column(Boolean, default=True, index=True) # Visibility toggle
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
