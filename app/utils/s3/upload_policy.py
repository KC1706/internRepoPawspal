#upload polices has to be inserted 
#adding new images requires adding new rules for that


from app.utils.s3.upload_types import uploadType

UPLOAD_RULES={
    
    uploadType.PET_OWNER_PROFILE:{
        "max_size_mb":2,
        "mime_types":["image/jpeg","image/png"],
        "path":"uploads/pet_owners/{user_id}/profile",
        "requires_entity_id": False,
    },
    uploadType.PET_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/pets/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.SERVICE_PROVIDER_PROFILE: {
        "max_size_mb": 2,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/service_providers/{user_id}/profile",
        "requires_entity_id": False,
    },
    uploadType.SERVICE_IMAGE: {
        "max_size_mb": 10,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/services/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.TIP_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/tips/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.BLOG_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/blogs/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.TEAM_IMAGE: {
        "max_size_mb": 3,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/teams/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.CATEGORY_IMAGE: {
        "max_size_mb": 3,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/categories/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.CLINIC_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png"],
        "path": "uploads/service_providers/{user_id}/clinic",
        "requires_entity_id": False,
    },
    uploadType.VACCINATION_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/vaccinations/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.NOTIFICATION_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/notifications/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.ADOPTION_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/adoption/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.BREEDIFY_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/breedify/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.MARKETPLACE_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/marketplace/{entity_id}/images",
        "requires_entity_id": True,
    },
    uploadType.SLIDER_IMAGE: {
        "max_size_mb": 5,
        "mime_types": ["image/jpeg", "image/png", "image/webp"],
        "path": "uploads/sliders/{entity_id}",
        "requires_entity_id": True, # entity_id will be "batch" or a specific slot id if needed
    },
    uploadType.LAB_RESULT_PDF: {
        "max_size_mb": 15,
        "mime_types": ["application/pdf"],
        "path": "uploads/lab_results/{user_id}",
        "requires_entity_id": False,
    },
}