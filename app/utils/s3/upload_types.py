#upload types (defined what is being uploaded)


from enum import Enum

class uploadType(str, Enum):
    PET_OWNER_PROFILE="pet_owner_profile"
    PET_IMAGE="pet_image"
    SERVICE_PROVIDER_PROFILE="service_provider_profile"
    SERVICE_IMAGE="service_image"
    TIP_IMAGE="tip_image"
    BLOG_IMAGE="blog_image"
    TEAM_IMAGE="team_image"
    CATEGORY_IMAGE="category_image"
    CLINIC_IMAGE="clinic_image"
    VACCINATION_IMAGE="vaccination_image"
    NOTIFICATION_IMAGE="notification_image"
    ADOPTION_IMAGE="adoption_image"
    BREEDIFY_IMAGE="breedify_image"
    MARKETPLACE_IMAGE="marketplace_image"
    SLIDER_IMAGE="slider_image"
    LAB_RESULT_PDF="lab_result_pdf"