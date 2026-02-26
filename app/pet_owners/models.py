
from sqlalchemy import Column, String, Date, Boolean, ForeignKey, JSON, UniqueConstraint, Enum, DECIMAL
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.config.database import Base
import enum
from app.common_enums import Species

class BloodGroupEnum(enum.Enum):
    A_pos = "A+"
    A_neg = "A-"
    B_pos = "B+"
    B_neg = "B-"
    AB_pos = "AB+"
    AB_neg = "AB-"
    O_pos = "O+"
    O_neg = "O-"

class PetOwner(Base):
    __tablename__ = "pet_owner"
    __table_args__ = (
        UniqueConstraint('owner_id', 'name', name='uq_owner_id_name'),
    )

    pet_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=False)
    special_id = Column(String(255))
    name = Column(String(100), nullable=False)
    gender = Column(String(20))  # Can be enum later
    dob = Column(Date)
    weight = Column(DECIMAL(5, 2))  # Weight in kg with 2 decimal places
    breed = Column(String(100), index=True)
    temperament = Column(String(255))
    color = Column(String(50))
    brief_info = Column(String(500))
    habits = Column(String(500))
    food_habit = Column(JSON)
    exercise_habit = Column(JSON)
    image_path = Column(String(500))
    video_path = Column(String(500))
    geo_enabled = Column(Boolean, default=False)
    geo_id = Column(String(255))
    species = Column(Enum(Species, name="species", create_type=False), nullable=True)
    address = Column(String(255))
    latitude = Column(String(50))
    longitude = Column(String(50))
    age = Column(JSON)
    blood_group = Column(Enum(BloodGroupEnum, values_callable=lambda x: [e.value for e in x]), nullable=True)