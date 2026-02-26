from sqlalchemy import Column, String, Boolean, ForeignKey, Integer, DECIMAL, Enum, JSON
from sqlalchemy.dialects.postgresql import UUID
import uuid
from datetime import datetime, timezone
from app.config.database import Base
from app.common_enums import Species
# from app.pet_owners.models import GenderEnum # Removed invalid import

class Adoption(Base):
    __tablename__ = "adoption"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(UUID(as_uuid=True), nullable=True) # FK removed to allow virtual Admin UUID
    
    # Pet Details
    name = Column(String(100), nullable=False)
    species = Column(Enum(Species, name="species", create_type=False), nullable=False, index=True)
    breed = Column(String(100), index=True)
    age = Column(String(50)) # e.g. "2 years", "5 months"
    gender = Column(String(20)) # simple string or reuse GenderEnum if mapped correctly
    color = Column(String(50))
    weight = Column(DECIMAL(5, 2))
    
    # Adoption Specifics
    # Adoption Specifics
    # fee removed per user request
    reason = Column(String(500))
    vaccinated = Column(Boolean, default=False, index=True)
    neutered = Column(Boolean, default=False, index=True)
    
    # Contact & Location
    contact_number = Column(String(20))
    city = Column(String(100))
    
    # Media
    image_path = Column(String(500)) # S3 Key
    
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(String(50), default=lambda: datetime.now(timezone.utc).isoformat(), index=True) # ISO format or use DateTime
