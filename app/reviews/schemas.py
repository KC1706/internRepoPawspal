from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from uuid import UUID

class ReviewCreate(BaseModel):
    appointment_id: UUID
    rating: int
    review: Optional[str] = None

class ReviewOut(BaseModel):
    id: UUID
    appointment_id: UUID
    owner_id: UUID
    provider_id: UUID
    rating: int
    review: Optional[str]
    created_at: datetime
    
    # Enriched data
    owner_name: Optional[str] = None
    profile_image_path: Optional[str] = None
    provider_name: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "appointment_id": "550e8400-e29b-41d4-a716-446655440001",
                "owner_id": "550e8400-e29b-41d4-a716-446655440002",
                "provider_id": "550e8400-e29b-41d4-a716-446655440003",
                "rating": 5,
                "review": "Awesome!",
                "created_at": "2024-02-04T12:00:00Z",
                "owner_name": "Karam",
                "profile_image_path": "https://cloudfront.net/profiles/user.jpg",
                "provider_name": "Paws Clinic"
            }
        }

class ServiceProviderReviewsResponse(BaseModel):
    average_rating: float = 0.0
    total_reviews: int = 0
    provider_name: Optional[str] = None
    provider_image: Optional[str] = None
    reviews: list[ReviewOut] = []

    model_config = {
        "json_schema_extra": {
            "example": {
                "average_rating": 4.8,
                "total_reviews": 12,
                "provider_name": "Paws Care Clinic",
                "provider_image": "https://cloudfront.net/profiles/clinic.jpg",
                "reviews": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "appointment_id": "550e8400-e29b-41d4-a716-446655440001",
                        "owner_id": "550e8400-e29b-41d4-a716-446655440002",
                        "provider_id": "550e8400-e29b-41d4-a716-446655440003",
                        "rating": 5,
                        "review": "Fastest and best service ever!",
                        "created_at": "2024-02-04T17:30:00Z",
                        "owner_name": "Karam",
                        "profile_image_path": "https://cloudfront.net/profiles/user.jpg",
                        "provider_name": "Paws Care Clinic"
                    }
                ]
            }
        }
    }

class MyReviewOut(BaseModel):
    id: UUID
    appointment_id: UUID
    provider_id: UUID
    rating: int
    review: Optional[str]
    created_at: datetime
    
    # Provider Details
    provider_name: Optional[str] = None
    provider_image: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "appointment_id": "550e8400-e29b-41d4-a716-446655440001",
                "provider_id": "550e8400-e29b-41d4-a716-446655440003",
                "rating": 5,
                "review": "Great service!",
                "created_at": "2024-02-04T12:00:00Z",
                "provider_name": "Paws Care Clinic",
                "provider_image": "https://cloudfront.net/profiles/clinic.jpg"
            }
        }

