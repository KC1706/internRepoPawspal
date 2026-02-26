import uuid
from enum import Enum

from sqlalchemy import Column, String, DateTime, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.config.database import Base


class SectionEnum(str, Enum):
    Technical_Team = "Technical Team"
    Executive_Leadership = "Executive Leadership"
    Board_of_Directors = "Board of Directors"


class Team(Base):
    __tablename__ = "teams"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    position = Column(String(100), nullable=False)

    section = Column(SAEnum(SectionEnum), nullable=False)

    linkedin_url = Column(String(255), nullable=True)
    image_path = Column(String(500), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
