from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base


class BreedingList(Base):
    __tablename__ = "breeding_list"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    pet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pet_owner.pet_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users_registration.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Fixed: nullable=True per review
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    
    # Stored as comma-separated string: "Labrador, Beagle"
    preferred_breeds: Mapped[str | None] = mapped_column(String(255), nullable=True)
    
    # Image URL/Key from S3
    image: Mapped[str | None] = mapped_column(String, nullable=True)

    vaccination_status: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    # GEO (NO PostGIS): store coordinates as floats
    # Fixed: nullable=True per review
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationship for Eager Loading
    # Use string "PetOwner" to avoid circular imports, assuming PetOwner is available in registry
    from sqlalchemy.orm import relationship
    pet = relationship("PetOwner", lazy="raise") # explicit join required
