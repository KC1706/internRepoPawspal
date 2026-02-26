from pydantic import BaseModel

from typing import Optional
from uuid import UUID



class BreedBase(BaseModel):
    name: str
    species: str

class BreedCreate(BreedBase):
    pass

class BreedUpdate(BaseModel):
    name: Optional[str] = None
    species: Optional[str] = None
    

class Breed(BreedBase):
    id: UUID

    class Config:
        from_attributes = True  # For SQLAlchemy model support (Pydantic v2)