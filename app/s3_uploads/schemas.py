from pydantic import BaseModel, Field
from app.utils.s3.upload_types import uploadType

class PresignRequest(BaseModel):
    upload_type: uploadType = Field(..., description="Type of upload (pet_owner_profile, pet_image, service_provider_profile, service_image)")
    mime_type: str = Field(..., description="MIME type of the file (e.g., 'image/jpeg', 'image/png'). File paths are also accepted and will be auto-detected.")
    file_size: int = Field(..., gt=0, description="File size in bytes (must be greater than 0)")
    entity_id: str | None = Field(None, description="Entity ID (required for pet_image and service_image upload types)")
    

class PresignResponse(BaseModel):
    object_key: str
    upload_payload: dict
    presigned_payload: dict # Alias for backward compatibility
    public_url: str

class SinglePresignDetail(BaseModel):
    object_key: str
    public_url: str

class MultiPresignResponse(BaseModel):
    results: list[SinglePresignDetail]
    summary: str