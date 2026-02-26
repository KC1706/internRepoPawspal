from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from uuid import UUID
import logging
from app.config.database import get_db
from .schemas import (
    PetCreate, PetUpdate, PetResponse, PetMiniResponse, PetOwnerProfileUpdate, 
    PetInfoWithVaccinations, VaccinationRecordResponse,
    AdminPetOwnerDetails, AdminPetOwnerListResponse, AdminPetOwnerFullDetails
)
from .crud import create_pet, get_pet_by_id, get_pets_by_owner, update_pet, delete_pet, get_all_pets, get_all_pets_grouped_by_owner
from .models import PetOwner
from app.core.dependencies import get_current_user, require_role
from app.authentication.models import UsersRegistration

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pet_owners", tags=["pet_owners"])

# ----------------- Create Pet -----------------
@router.post("/", response_model=PetResponse)
def create_pet_endpoint(
    pet: PetCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "pet_owner":
        raise HTTPException(status_code=403, detail="Only pet owners can create pets")

    pet_data = pet.model_dump()
    pet_data["owner_id"] = current_user.user_id

    # Check if pet with same owner_id and name already exists
    duplicate_pet = db.query(PetOwner).filter(
        PetOwner.owner_id == current_user.user_id,
        PetOwner.name == pet_data["name"]
    ).first()
    if duplicate_pet:
        raise HTTPException(status_code=409, detail="Same pet with this owner_id is already added")

    # Check if pet_id already exists
    existing = get_pet_by_id(db, pet.pet_id)
    if existing:
        raise HTTPException(status_code=400, detail="Pet ID already exists")

    new_pet = create_pet(db, pet_data)
    return PetResponse.model_validate(new_pet)

# ----------------- Get My Pets -----------------
@router.get("/", response_model=list[PetResponse])
def get_my_pets(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "pet_owner":
        raise HTTPException(status_code=403, detail="Only pet owners can view their pets")

    owner_id = current_user.user_id
    pets = get_pets_by_owner(db, owner_id)
    return [PetResponse.model_validate(pet) for pet in pets]

# ----------------- Get Specific Pet -----------------
@router.get("/{pet_id}", response_model=PetResponse)
def get_pet(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    pet = get_pet_by_id(db, pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")

    if current_user.role != "pet_owner" or str(pet.owner_id) != str(current_user.user_id):
        raise HTTPException(status_code=403, detail="Not authorized to view this pet")

    return PetResponse.model_validate(pet)

# ----------------- Update Pet -----------------
@router.put("/{pet_id}", response_model=PetResponse)
def update_pet_endpoint(
    pet_id: UUID,
    pet: PetUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    pet_db = get_pet_by_id(db, pet_id)
    if not pet_db:
        raise HTTPException(status_code=404, detail="Pet not found")

    if current_user.role != "pet_owner" or str(pet_db.owner_id) != str(current_user.user_id):
        raise HTTPException(status_code=403, detail="Not authorized to update this pet")

    pet_data = pet.model_dump(exclude_unset=True)
    updated_pet = update_pet(db, pet_id, pet_data)
    return PetResponse.model_validate(updated_pet)

# ----------------- Delete Pet -----------------
@router.delete("/{pet_id}")
def delete_pet_endpoint(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    pet = get_pet_by_id(db, pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")

    if current_user.role != "pet_owner" or str(pet.owner_id) != str(current_user.user_id):
        raise HTTPException(status_code=403, detail="Not authorized to delete this pet")

    delete_pet(db, pet_id)
    return {"detail": "Pet deleted successfully"}

# ----------------- Admin: Get All Pets -----------------
@router.get("/admin/all", response_model=list[PetMiniResponse])
def get_all_pets_admin(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    pets = get_all_pets(db)
    return [PetMiniResponse.model_validate(pet) for pet in pets]

# ----------------- Admin: Get All Pets Grouped by Owner -----------------
@router.get("/admin/grouped", response_model=dict)
def get_all_pets_grouped(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
   
    
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    grouped = get_all_pets_grouped_by_owner(db)
    
    # Build response with owner details
    result = {}
    for owner_id, pets in grouped.items():
        owner = db.query(UsersRegistration).filter(UsersRegistration.user_id == owner_id).first()
        result[str(owner_id)] = {
            "owner_details": {
                "owner_id": str(owner_id),
                "email": owner.email if owner else None,
                "mobile": owner.mobile if owner else None,
                "name": owner.name if owner else None
            },
            "pets": [PetMiniResponse.model_validate(pet) for pet in pets]
        }
    
    return result

# updating pet owner profile

@router.put("/update/pet_owner/profile")
async def update_pet_owner_profile(
    payload: PetOwnerProfileUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        user = (
            db.query(UsersRegistration)
            .filter(UsersRegistration.user_id == current_user.user_id)
            .first()
        )
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Update only provided fields
        if payload.name is not None:
            user.name = payload.name
        if payload.city is not None:
            user.city = payload.city
        if payload.profile_image_path is not None:
            user.profile_image_path = payload.profile_image_path

        db.commit()
        db.refresh(user)
        return {"message": "Profile updated successfully"}

    except Exception as e:
        db.rollback()
        # Optional: log e
        raise HTTPException(status_code=500, detail="Unexpected error while updating profile")

# ----------------- Get Pet Information with Vaccinations -----------------
@router.get(
    "/info/{pet_id}", 
    response_model=PetInfoWithVaccinations,
    status_code=status.HTTP_200_OK,
    summary="Get Complete Pet Information with Vaccination History",
    description="""
    Retrieve comprehensive pet information including all details and vaccination records.
    
    **Features:**
    - Complete pet profile (demographics, habits, location, media, etc.)
    - Full vaccination history with vaccine details
    - Auto-calculated pet age from date of birth
    - Vaccination count for quick overview
    
    **Access Control:**
    - Pet Owners: Can only view their own pets
    - Service Providers: Can view any pet (for appointments)
    - Admins: Can view any pet
    """,
    responses={
        200: {
            "description": "Successfully retrieved pet information",
            "content": {
                "application/json": {
                    "example": {
                        "pet_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                        "owner_id": "f9e8d7c6-b5a4-3210-fedc-ba0987654321",
                        "name": "Max",
                        "breed": "Golden Retriever",
                        "species": "Dog",
                        "weight": 25.5,
                        "gender": "male",
                        "dob": "2023-03-15",
                        "age": {"years": 1, "months": 10},
                        "color": "Golden",
                        "blood_group": "A+",
                        "temperament": "Friendly and playful",
                        "image_path": "pets/max_profile.jpg",
                        "vaccinations": [
                            {
                                "id": "v1a2b3c4-d5e6-f789-0abc-def123456789",
                                "vaccination_date": "2024-01-15T10:30:00Z",
                                "vaccine_name": "Rabies Vaccine",
                                "stage_label": "Booster Shot",
                                "dose_tag": "booster",
                                "provider_name": "Dr. Ahmed Hassan",
                                "clinic_name": "Happy Pets Clinic",
                                "image_paths": ["vaccinations/vax1.jpg", "vaccinations/vax2.jpg"],
                                "source": "provider"
                            }
                        ],
                        "total_vaccinations": 1
                    }
                }
            }
        },
        400: {
            "description": "Invalid pet ID format",
            "content": {
                "application/json": {
                    "example": {"detail": "Invalid UUID format for pet_id"}
                }
            }
        },
        401: {
            "description": "Not authenticated",
            "content": {
                "application/json": {
                    "example": {"detail": "Not authenticated"}
                }
            }
        },
        403: {
            "description": "Not authorized to access this pet",
            "content": {
                "application/json": {
                    "example": {"detail": "Not authorized to view this pet"}
                }
            }
        },
        404: {
            "description": "Pet not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Pet not found"}
                }
            }
        },
        500: {
            "description": "Internal server error",
            "content": {
                "application/json": {
                    "example": {"detail": "An unexpected error occurred while fetching pet information"}
                }
            }
        }
    },
    tags=["Pet Information"]
)
def get_pet_info_with_vaccinations(
    pet_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    ## Get Complete Pet Information with Vaccination History
    
    Fetches all pet details including vaccination records in a single optimized query.
    
    ### Parameters:
    - **pet_id** (UUID): Unique identifier of the pet
    
    ### Returns:
    - Complete pet profile with all fields
    - List of vaccination records (sorted by date, newest first)
    - Total vaccination count
    
    ### Authorization:
    - Requires valid JWT token
    - Pet owners can only access their own pets
    - Service providers and admins can access any pet
    """
    try:
        from app.vaccinations.models import PetVaccinationRecord, RoadmapStage, Vaccines
        from dateutil.relativedelta import relativedelta
        from datetime import date
        
        logger.info(f"Fetching pet information for pet_id: {pet_id}")
        
        # Validate UUID format
        try:
            _ = UUID(str(pet_id))
        except ValueError:
            logger.warning(f"Invalid UUID format provided: {pet_id}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid UUID format for pet_id"
            )
        
        # Fetch pet
        pet = get_pet_by_id(db, pet_id)
        if not pet:
            logger.warning(f"Pet not found: {pet_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pet not found"
            )
        
        # Extract user info safely
        try:
            role = current_user["role"] if isinstance(current_user, dict) else current_user.role
            user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
        except (KeyError, AttributeError) as e:
            logger.error(f"Error extracting user info from token: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )
        
        # Authorization check for pet owners
        if role == "pet_owner" and str(pet.owner_id) != str(user_id):
            logger.warning(f"Unauthorized access attempt by user {user_id} for pet {pet_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view this pet"
            )
        
        logger.info(f"Authorization successful for user {user_id} (role: {role})")
        
        # Fetch vaccination records with joins
        try:
            vaccination_records = db.query(
                PetVaccinationRecord,
                RoadmapStage,
                Vaccines
            ).join(
                RoadmapStage, PetVaccinationRecord.stage_id == RoadmapStage.id
            ).join(
                Vaccines, RoadmapStage.vaccine_id == Vaccines.id
            ).filter(
                PetVaccinationRecord.pet_id == pet_id
            ).order_by(
                PetVaccinationRecord.vaccination_date.desc()
            ).all()
            
            logger.info(f"Found {len(vaccination_records)} vaccination records for pet {pet_id}")
            
        except SQLAlchemyError as e:
            logger.error(f"Database error while fetching vaccination records: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error retrieving vaccination records"
            )
        
        # Build vaccination response
        vaccinations = []
        for record, stage, vaccine in vaccination_records:
            try:
                vaccinations.append(VaccinationRecordResponse(
                    id=record.id,
                    vaccination_date=record.vaccination_date,
                    vaccine_name=vaccine.vaccine_name,
                    stage_label=stage.stage_label,
                    dose_tag=stage.dose_tag.value if hasattr(stage.dose_tag, 'value') else str(stage.dose_tag),
                    provider_name=record.provider_name,
                    clinic_name=record.clinic_name,
                    clinic_location=record.clinic_location,
                    notes=record.notes,
                    image_paths=record.image_paths,
                    source=record.source.value if hasattr(record.source, 'value') else str(record.source)
                ))
            except Exception as e:
                logger.error(f"Error processing vaccination record {record.id}: {e}", exc_info=True)
                continue
        
        # Calculate age
        age_dict = pet.age  # Default to DB value
        if pet.dob:
            try:
                today = date.today()
                delta = relativedelta(today, pet.dob)
                age_dict = {"years": delta.years, "months": delta.months}
            except Exception as e:
                logger.warning(f"Error calculating age for pet {pet_id}: {e}")

        # Safe Enum Extraction Helpers
        def get_enum_value(field_value):
            if hasattr(field_value, 'value'):
                return field_value.value
            return str(field_value) if field_value is not None else None

        # Build response
        try:
            response = PetInfoWithVaccinations(
                pet_id=pet.pet_id,
                owner_id=pet.owner_id,
                name=pet.name,
                breed=pet.breed,
                species=get_enum_value(pet.species),
                weight=float(pet.weight) if pet.weight is not None else None,
                gender=get_enum_value(pet.gender), # Handle if gender becomes Enum later
                dob=pet.dob,
                age=age_dict,
                color=pet.color,
                blood_group=get_enum_value(pet.blood_group),
                special_id=pet.special_id,
                temperament=pet.temperament,
                brief_info=pet.brief_info,
                habits=pet.habits,
                food_habit=pet.food_habit,
                exercise_habit=pet.exercise_habit,
                image_path=pet.image_path,
                video_path=pet.video_path,
                address=pet.address,
                latitude=pet.latitude,
                longitude=pet.longitude,
                geo_enabled=pet.geo_enabled,
                geo_id=pet.geo_id,
                vaccinations=vaccinations,
                total_vaccinations=len(vaccinations)
            )
            
            logger.info(f"Successfully retrieved pet information for pet {pet_id}")
            return response
            
        except Exception as e:
            logger.error(f"Error building response for pet {pet_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error formatting pet information response"
            )
    
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Catch any unexpected errors
        logger.error(f"Unexpected error in get_pet_info_with_vaccinations: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while fetching pet information"
        )

# ----------------- Admin: Get All Pet Owners with Full Details -----------------
@router.get(
    "/admin/owners/list",
    response_model=AdminPetOwnerListResponse,
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Get All Pet Owners with Complete Information",
    description="""
    **Admin-only endpoint** to retrieve all pet owners with comprehensive details.
    
    **Features:**
    - Complete user information (name, email, mobile, city, etc.)
    - Account status (verified, active)
    - Registration method detection (Firebase Phone vs Google OAuth)
    - FCM token status for push notifications
    - Pet count and names per owner
    - Pagination support
    - Filtering by name, email, or mobile
    - Summary statistics
    
    **Registration Method Detection:**
    - `firebase_phone`: User registered with phone number (has mobile)
    - `google_oauth`: User registered via Google (has email, no mobile)
    - `unknown`: Cannot determine method
    
    **Access Control:**
    - **ADMIN ONLY** - Returns 403 for non-admin users
    """,
    responses={
        200: {"description": "Successfully retrieved pet owners list"},
        403: {"description": "Not authorized - Admin only"},
        500: {"description": "Internal server error"}
    },
    tags=["Admin - Pet Owners"]
)
def admin_get_all_pet_owners(
    page: int = Query(1, ge=1, description="Page number (starts from 1)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    search: Optional[str] = Query(None, description="Search by name, email, or mobile"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Admin-only endpoint to get all pet owners with complete information"""
    try:
        from math import ceil
        
        logger.info(f"Admin pet owner list requested by user {current_user.get('user_id')}")
        
        # Strict admin check
        role = current_user.get("role") if isinstance(current_user, dict) else getattr(current_user, "role", None)
        if role != "admin":
            logger.warning(f"Non-admin user attempted to access admin pet owners list")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required"
            )
        
        try:
            # Base query for pet owners only
            query = db.query(UsersRegistration).filter(UsersRegistration.role == "pet_owner")
            
            # Apply search filter if provided
            if search:
                search_term = f"%{search}%"
                query = query.filter(
                    (UsersRegistration.name.ilike(search_term)) |
                    (UsersRegistration.email.ilike(search_term)) |
                    (UsersRegistration.mobile.ilike(search_term))
                )
            
            # Get total count before pagination
            total_count = query.count()
            
            # Calculate pagination
            total_pages = ceil(total_count / page_size) if total_count > 0 else 1
            offset = (page - 1) * page_size
            
            # Fetch paginated users
            users = query.order_by(UsersRegistration.created_at.desc()).offset(offset).limit(page_size).all()
            
            logger.info(f"Found {total_count} pet owners, returning page {page} of {total_pages}")
            
        except SQLAlchemyError as e:
            logger.error(f"Database error while fetching pet owners: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error retrieving pet owners from database"
            )
        
        # Build response with pet details for each owner
        owners_list = []
        stats = {"firebase": 0, "google": 0, "with_fcm": 0, "active": 0}
        
        for user in users:
            try:
                # Fetch pets for this owner
                pets = db.query(PetOwner).filter(PetOwner.owner_id == user.user_id).all()
                pet_names = [pet.name for pet in pets] if pets else []
                
                # Infer registration method
                registration_method = "unknown"
                if user.mobile:
                    registration_method = "firebase_phone"
                    stats["firebase"] += 1
                elif user.email and not user.mobile:
                    registration_method = "google_oauth"
                    stats["google"] += 1
                
                # Check FCM token
                has_fcm = bool(user.fcm_token)
                if has_fcm:
                    stats["with_fcm"] += 1
                
                if user.is_active:
                    stats["active"] += 1
                
                # Truncate FCM token for security
                fcm_preview = None
                if user.fcm_token:
                    fcm_preview = user.fcm_token[:20] + "..." if len(user.fcm_token) > 20 else user.fcm_token
                
                owners_list.append(AdminPetOwnerDetails(
                    user_id=user.user_id,
                    name=user.name,
                    email=user.email,
                    mobile=user.mobile,
                    role=user.role,
                    city=user.city,
                    profile_image_path=user.profile_image_path,
                    is_verified=user.is_verified,
                    is_active=user.is_active,
                    created_at=user.created_at,
                    updated_at=user.updated_at,
                    registration_method=registration_method,
                    has_fcm_token=has_fcm,
                    fcm_token_preview=fcm_preview,
                    total_pets=len(pets),
                    pet_names=pet_names
                ))
                
            except Exception as e:
                logger.error(f"Error processing user {user.user_id}: {e}")
                continue
        
        response = AdminPetOwnerListResponse(
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            owners=owners_list,
            total_firebase_users=stats["firebase"],
            total_google_users=stats["google"],
            total_with_fcm=stats["with_fcm"],
            total_active=stats["active"]
        )
        
        logger.info(f"Successfully returned {len(owners_list)} pet owners")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in admin_get_all_pet_owners: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while fetching pet owners"
        )

# ----------------- Admin: Toggle Pet Owner Status (Smart Block/Unblock) -----------------
@router.post(
    "/admin/owners/{user_id}/toggle-status",
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Toggle Pet Owner Status",
    description="""
    **Admin-only endpoint** to intelligently switch a pet owner's active status.
    
    **Behavior:**
    - If user is **Active** (`is_active: true`) -> **Blocks** the user (`is_active: false`).
    - If user is **Blocked** (`is_active: false`) -> **Unblocks** the user (`is_active: true`).
    
    This avoids the need for separate block/unblock buttons in the UI.
    """,
    responses={
        200: {
            "description": "Status toggled successfully",
            "content": {
                "application/json": {
                    "example": {
                        "message": "User Ahmed is now Blocked",
                        "new_status": "Blocked",
                        "is_active": False
                    }
                }
            }
        },
        403: {"description": "Access denied - Admin role required"},
        404: {"description": "User not found in pet owner records"},
        500: {"description": "Internal database or server error"}
    },
    tags=["Admin - Pet Owners"]
)
def admin_toggle_pet_owner_status(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Admin-only endpoint to toggle pet owner active/blocked status"""
    try:
        logger.info(f"Admin status toggle requested for user {user_id} by {current_user.get('user_id')}")
        
        # Strict admin check
        role = current_user.get("role") if isinstance(current_user, dict) else getattr(current_user, "role", None)
        if role != "admin":
            logger.warning(f"Unauthorized toggle alert: User {current_user.get('user_id')} role={role}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required"
            )
        
        # Fetch user
        user = db.query(UsersRegistration).filter(
            UsersRegistration.user_id == user_id,
            UsersRegistration.role == "pet_owner"
        ).first()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pet owner not found or user is not a pet owner"
            )
        
        # Toggle logic
        old_status = "Active" if user.is_active else "Blocked"
        user.is_active = not user.is_active
        new_status = "Active" if user.is_active else "Blocked"
        
        db.commit()
        db.refresh(user)
        
        logger.info(f"User {user_id} status updated successfully: {old_status} -> {new_status}")
        
        return {
            "message": f"User {user.name} is now {new_status}",
            "user_id": user_id,
            "new_status": new_status,
            "is_active": user.is_active
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Critical error in toggle status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during status update"
        )


# ----------------- Admin: Get Pet Owner Full Details -----------------
@router.get(
    "/admin/owners/{user_id}",
    response_model=AdminPetOwnerFullDetails,
    summary="[ADMIN] Get Pet Owner Deep Details",
    description="""
    **Admin-only endpoint** to fetch everything the system knows about a specific pet owner.
    
    **Data Provided:**
    - Full Personal Profile (Name, Email, Mobile, City, etc.)
    - Detailed Pets context (Breed, Weight, Age, Habits, Profile Images)
    - Sensitive Tokens (Full FCM token for push notification debugging)
    - System metadata (Creation date, Verification status, Active status)
    """,
    responses={
        200: {"description": "Full details successfully retrieved"},
        403: {"description": "Restricted - Admin only"},
        404: {"description": "User ID does not match any pet owner"},
        500: {"description": "Server failure during data aggregation"}
    },
    tags=["Admin - Pet Owners"]
)
def admin_get_pet_owner_details(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Admin-only endpoint for comprehensive user inspection"""
    try:
        logger.info(f"Admin inspection request for user {user_id}")
        
        # Admin validation
        role = current_user.get("role") if isinstance(current_user, dict) else getattr(current_user, "role", None)
        if role != "admin":
            raise HTTPException(status_code=403, detail="Admin authorization required")
        
        # Optimized user fetch
        user = db.query(UsersRegistration).filter(
            UsersRegistration.user_id == user_id,
            UsersRegistration.role == "pet_owner"
        ).first()
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found or is not a pet owner")
        
        # Aggregated pet data
        pets = db.query(PetOwner).filter(PetOwner.owner_id == user.user_id).all()
        pet_names = [pet.name for pet in pets]
        
        # Registration detection logic
        registration_method = "unknown"
        if user.mobile:
            registration_method = "firebase_phone"
        elif user.email:
            registration_method = "google_oauth"
            
        fcm_preview = user.fcm_token[:20] + "..." if user.fcm_token and len(user.fcm_token) > 20 else user.fcm_token
        
        return AdminPetOwnerFullDetails(
            user_id=user.user_id,
            name=user.name,
            email=user.email,
            mobile=user.mobile,
            role=user.role,
            city=user.city,
            profile_image_path=user.profile_image_path,
            is_verified=user.is_verified,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
            registration_method=registration_method,
            has_fcm_token=bool(user.fcm_token),
            fcm_token_preview=fcm_preview,
            fcm_token=user.fcm_token, # Admin gets the full token
            total_pets=len(pets),
            pet_names=pet_names,
            pets=[PetResponse.model_validate(p) for p in pets]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Aggregation error in detail view: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error assembling user profile")

