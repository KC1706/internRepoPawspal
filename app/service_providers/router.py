from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from typing import List, Optional
from math import radians, cos, sin, sqrt, atan2, ceil
from sqlalchemy.orm import Session, selectinload, joinedload
from sqlalchemy import or_, and_
from uuid import UUID
import logging

from app.config.database import get_db
from . import crud, models, schemas
from app.core.dependencies import get_current_user
from app.authentication.models import UsersRegistration
from app.services.models import Service
from app.category.models import Category
from app.appointments.models import Appointment
from app.utils.notifications import send_admin_notification_task, notify_sp_approved, notify_sp_profile_rejected
from app.utils.audit import log_action_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/service_providers", tags=["Service Provider Management"])

# ----------------- Helper: Haversine distance -----------------
def haversine(lat1, lon1, lat2, lon2):
    try:
        R = 6371  # Radius of Earth in km
        lat1, lon1, lat2, lon2 = map(float, [lat1, lon1, lat2, lon2])
        d_lat = radians(lat2 - lat1)
        d_lon = radians(lon2 - lon1)
        a = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return R * c
    except (ValueError, TypeError):
        return None

# ----------------- Public: Get approved service providers -----------------
@router.get("/approved", response_model=List[schemas.ServiceProviderMiniResponse])
def get_approved_service_providers(db: Session = Depends(get_db)):
    providers = db.query(models.ServiceProvider).filter(models.ServiceProvider.status == "approved").all()
    return [schemas.ServiceProviderMiniResponse.model_validate(sp) for sp in providers]

# ----------------- Public: Get nearby service providers by location -----------------
# ----------------- Public: Get nearby service providers by location -----------------
@router.get("/nearby", response_model=List[schemas.ServiceProviderNearbyResponse])
def get_nearby_service_providers(
    latitude: float = Query(..., description="User's latitude"),
    longitude: float = Query(..., description="User's longitude"),
    radius_km: float = 5,
    search: Optional[str] = Query(None, description="Search by SP name, Clinic, Service, or Category"),
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    try:
        # 1. Bounding Box Optimization (approximate 1 degree ~ 111km)
        # Avoid scanning the whole table by filtering roughly fast first
        lat_range = radius_km / 111.0
        # Handle pole proximity or safely default
        safe_cos = abs(cos(radians(latitude))) if abs(cos(radians(latitude))) > 0.0001 else 1.0
        lon_range = radius_km / (111.0 * safe_cos)

        min_lat, max_lat = latitude - lat_range, latitude + lat_range
        min_lon, max_lon = longitude - lon_range, longitude + lon_range

        # Cast string coordinates to float for comparison, 
        # filtering out nulls and empty strings to avoid "invalid input syntax" error
        from sqlalchemy import cast, Float
        
        query = db.query(models.ServiceProvider).filter(
            models.ServiceProvider.status == "approved",
            models.ServiceProvider.latitude.is_not(None),
            models.ServiceProvider.latitude != "",
            models.ServiceProvider.longitude.is_not(None),
            models.ServiceProvider.longitude != "",
            cast(models.ServiceProvider.latitude, Float).between(min_lat, max_lat),
            cast(models.ServiceProvider.longitude, Float).between(min_lon, max_lon)
        )

        # 2. Search Filter (Optional)
        if search:
            search_term = f"%{search}%"
            # Join services and categories to search within them
            query = query.outerjoin(models.ServiceProvider.services).outerjoin(Service.category).filter(
                or_(
                    models.ServiceProvider.name.ilike(search_term),
                    models.ServiceProvider.clinic_name.ilike(search_term),
                    # models.ServiceProvider.speciality.ilike(search_term),
                    Service.service_name.ilike(search_term),
                    Category.name.ilike(search_term)
                )
            ).distinct()

        # 3. Eager Load Data (Fetch Services & Categories efficiently)
        query = query.options(
            selectinload(models.ServiceProvider.services).joinedload(Service.category)
        )

        # 4. Fetch Candidates
        candidates = query.all()

        # 5. Exact Distance Calculation & Mapping
        results = []
        for sp in candidates:
            try:
                if not sp.latitude or not sp.longitude: 
                    continue
                    
                sp_lat, sp_lon = float(sp.latitude), float(sp.longitude)
                dist = haversine(latitude, longitude, sp_lat, sp_lon)
                
                if dist <= radius_km:
                    # Map Services and flatten Categories
                    service_list = []
                    category_names = set()
                    
                    if sp.services:
                        for svc in sp.services:
                            cat_name = svc.category.name if svc.category else None
                            if cat_name:
                                category_names.add(cat_name)
                            
                            service_list.append(schemas.ServiceNearbyResponse(
                                service_id=svc.service_id,
                                service_name=svc.service_name,
                                price=svc.price,
                                duration=svc.duration,
                                description=svc.description,
                                service_image_path=svc.service_image_path,
                                category_name=cat_name
                            ))

                    results.append(schemas.ServiceProviderNearbyResponse(
                        sp_id=sp.sp_id,
                        name=sp.name,
                        experience=sp.experience,
                        profile_image_path=sp.profile_image_path,
                        clinic_name=sp.clinic_name,
                        clinic_image_path=sp.clinic_image_path,
                        speciality=sp.speciality,
                        status=sp.status,
                        latitude=sp.latitude,
                        longitude=sp.longitude,
                        distance_km=round(dist, 2),
                        average_rating=sp.average_rating,
                        total_reviews=sp.total_reviews,
                        services=service_list,
                        categories=list(category_names)
                    ))
            except (ValueError, TypeError):
                continue

        # 6. Sort by distance and Paginate
        results.sort(key=lambda x: x.distance_km)
        
        return results[offset : offset + limit]

    except Exception as e:
        logger.error(f"Error in get_nearby_service_providers: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch nearby providers")

# ------------------------------------------------
# Get single service provider
# ------------------------------------------------
@router.get("/{sp_id}", response_model=schemas.ServiceProviderResponse)
def get_service_provider(sp_id: UUID, db: Session = Depends(get_db)):
    sp = crud.get_service_provider_by_id(db, sp_id)
    if not sp:
        raise HTTPException(status_code=404, detail="No service provider profile found for the given ID.")

    return schemas.ServiceProviderResponse.model_validate(sp)

# ----------------- Create new service provider profile (SP only) -----------------
@router.post("/", response_model=schemas.ServiceProviderResponse)
@router.post("/", response_model=schemas.ServiceProviderResponse)
def create_service_provider(
    data: schemas.ServiceProviderCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "service_provider":
        raise HTTPException(status_code=403, detail="Access denied: Only service providers can create their profile.")

    # Check if user already has a service provider profile
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    existing = crud.get_service_provider_by_id(db, user_id)
    if existing:
        raise HTTPException(status_code=400, detail="Profile already exists: You have already created a service provider profile.")

    # Always use name, email, phone from current_user
    sp_data = data.model_dump()
    sp_data["sp_id"] = user_id
    sp_data["status"] = "pending"
    sp_data["name"] = current_user["name"] if isinstance(current_user, dict) else current_user.name
    sp_data["email"] = current_user["email"] if isinstance(current_user, dict) else current_user.email
    sp_data["phone"] = current_user.get("mobile") if isinstance(current_user, dict) else getattr(current_user, "mobile", None)

    created_sp = crud.create_service_provider(db, sp_data)
    
    # Notify Admins (Background)
    background_tasks.add_task(
        send_admin_notification_task,
        title="🏥 New Service Provider",
        body=f"{sp_data['name']} has registered as a service provider.",
        data={"sp_id": str(created_sp.sp_id), "screen": "admin_sp_list", "type": "new_sp"}
    )
    
    # Audit Log
    if background_tasks:
        background_tasks.add_task(
            log_action_task,
            action="register_service_provider",
            entity_type="service_provider",
            entity_id=str(created_sp.sp_id),
            actor_id=created_sp.sp_id,
            actor_email=created_sp.email,
            actor_role="service_provider",
            details={
                "name": created_sp.name,
                "email": created_sp.email,
                "business_type": sp_data["business_type"]
            }
        )

    return schemas.ServiceProviderResponse.model_validate(created_sp)

# ----------------- Update Service Provider (SP only) -----------------
@router.put("/{sp_id}", response_model=schemas.ServiceProviderResponse)
def update_service_provider(
    sp_id: UUID,
    data: schemas.ServiceProviderUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    if role != "service_provider" or str(user_id) != str(sp_id):
        raise HTTPException(status_code=403, detail="Access denied: You can only update your own service provider profile.")

    update_data = data.model_dump(exclude_unset=True)
    
    # Allow updating Name and Phone (Mobile) in the main User record
    if not isinstance(current_user, dict):
        user_modified = False
        if "name" in update_data and update_data["name"]:
            current_user.name = update_data["name"]
            user_modified = True
            
        if "phone" in update_data and update_data["phone"]:
            current_user.mobile = update_data["phone"]
            user_modified = True
            
        if user_modified:
            db.add(current_user)
            # No explicit commit here; crud.update_service_provider will commit the transaction

    # Ensure consistency: use the (potentially updated) user details for the SP record
    current_name = current_user["name"] if isinstance(current_user, dict) else current_user.name
    current_email = current_user["email"] if isinstance(current_user, dict) else current_user.email
    current_mobile = current_user.get("mobile") if isinstance(current_user, dict) else getattr(current_user, "mobile", None)

    update_data["name"] = current_name
    update_data["email"] = current_email
    if current_mobile:
         update_data["phone"] = current_mobile
         
    updated_sp = crud.update_service_provider(db, sp_id, update_data)
    if not updated_sp:
        raise HTTPException(status_code=404, detail="No service provider profile found to update.")

    return schemas.ServiceProviderResponse.model_validate(updated_sp)

# ----------------- Admin: Profile Moderation -----------------
@router.post("/{sp_id}/approve", response_model=schemas.ServiceProviderResponse)
def approve_service_provider(
    sp_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Access denied: Only admins can approve service provider profiles.")

    sp = crud.approve_service_provider(db, sp_id)
    if not sp:
        raise HTTPException(status_code=404, detail="No service provider profile found to approve.")
    
    # Notify the Service Provider (Background)
    # We need to create a wrapper or just use the utility since it's a single user notification,
    # but for best performance we can wrap it in a lambda or simple func if needed, 
    # OR since create_and_send_notification is sync, we should ideally wrap it.
    # However, define a small inline wrapper or use add_task with the function directly if it was async or if we accept it runs in threadpool.
    # Because create_and_send_notification uses DB session passed in, we must be careful with BackgroundTasks and DB sessions closing.
    # Best practice: Use a task function that creates its own session (like send_admin_notification_task).
    
    # Let's create a quick ad-hoc wrapper for this specific call or add to utils. 
    # For now, to keep it clean, I'll assume we can run it here, but wait, DB session might close.
    # Actually, fastAPI BackgroundTasks run after response, but strict dependency injection DB session closes after request.
    # So we MUST use a fresh session in background task.
    
    # I will define a helper task for this in the router or utils. 
    # Let's use a lambda that calls a new task-safe wrapper or just add a task-safe wrapper for this too?
    # Simpler: Just make notify_sp_approved take a db session, and we create a wrapper here.
    
    def background_notify_sp_approved(sp_id: UUID, sp_name: str):
        new_db = get_db().__next__() # Manually get session
        try:
            notify_sp_approved(new_db, sp_id, sp_name)
        finally:
            new_db.close()

    background_tasks.add_task(background_notify_sp_approved, sp.sp_id, sp.name)

    # Audit Log
    background_tasks.add_task(
        log_action_task,
        action="approve_service_provider",
        entity_type="service_provider",
        entity_id=str(sp.sp_id),
        actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else (current_user.email or "admin"),
        actor_role="admin",
        details={
            "sp_name": sp.name,
            "sp_email": sp.email
        }
    )

    return schemas.ServiceProviderResponse.model_validate(sp)

@router.post("/{sp_id}/decline", response_model=schemas.ServiceProviderResponse)
def decline_service_provider(
    sp_id: UUID,
    background_tasks: BackgroundTasks,
    reason: str = Query("Criteria not met", description="Reason for decline"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Access denied: Only admins can decline service provider profiles.")

    sp = crud.decline_service_provider(db, sp_id)
    if not sp:
        raise HTTPException(status_code=404, detail="No service provider profile found to decline.")
    
    # Notify SP about rejection
    notify_sp_profile_rejected(db, sp.sp_id, reason)

    # Audit Log
    background_tasks.add_task(
        log_action_task,
        action="decline_service_provider",
        entity_type="service_provider",
        entity_id=str(sp.sp_id),
        actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else (current_user.email or "admin"),
        actor_role="admin",
        details={
            "sp_name": sp.name,
            "sp_email": sp.email,
            "reason": reason
        }
    )

    return schemas.ServiceProviderResponse.model_validate(sp)

@router.post("/{sp_id}/block", response_model=schemas.ServiceProviderResponse)
def block_service_provider(
    sp_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Access denied: Only admins can block service provider profiles.")

    sp = crud.block_service_provider(db, sp_id)
    if not sp:
        raise HTTPException(status_code=404, detail="No service provider profile found to block.")

    # Audit Log
    background_tasks.add_task(
        log_action_task,
        action="block_service_provider",
        entity_type="service_provider",
        entity_id=str(sp.sp_id),
        actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else (current_user.email or "admin"),
        actor_role="admin",
        details={
            "sp_name": sp.name,
            "sp_email": sp.email
        }
    )

    return schemas.ServiceProviderResponse.model_validate(sp)

@router.post("/{sp_id}/unblock", response_model=schemas.ServiceProviderResponse)
def unblock_service_provider(
    sp_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user["role"] if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Access denied: Only admins can unblock service provider profiles.")

    sp = crud.unblock_service_provider(db, sp_id)
    if not sp:
        raise HTTPException(status_code=404, detail="No service provider profile found to unblock.")

    # Audit Log
    background_tasks.add_task(
        log_action_task,
        action="unblock_service_provider",
        entity_type="service_provider",
        entity_id=str(sp.sp_id),
        actor_id=current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id,
        actor_email=current_user.get("email") if isinstance(current_user, dict) else (current_user.email or "admin"),
        actor_role="admin",
        details={
            "sp_name": sp.name,
            "sp_email": sp.email
        }
    )

    return schemas.ServiceProviderResponse.model_validate(sp)

# ----------------- Admin: Get all service providers (Advanced) -----------------
@router.get(
    "/admin/list",
    response_model=schemas.AdminSPListResponse,
    summary="[ADMIN] High-Performance SP List",
    description="""
    **Admin-only endpoint** to retrieve all service providers with comprehensive details.
    
    Features:
    - Complete user registration + SP profile aggregation
    - Service and Appointment counts
    - Pagination & Search (name, email, phone, speciality)
    - Summary statistics for the dashboard
    """,
    responses={
        200: {"description": "Successfully retrieved SP list"},
        403: {"description": "Admin access required"},
        500: {"description": "Internal error"}
    }
)
def admin_get_sp_list(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search by name, email, or speciality"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Admin-only endpoint to get all service providers with complete information"""
    try:
        # Admin check
        role = current_user["role"] if isinstance(current_user, dict) else current_user.role
        if role != "admin":
             raise HTTPException(status_code=403, detail="Admin access required")

        # Base query joining Registration and SP profile
        query = db.query(UsersRegistration).filter(UsersRegistration.role == "service_provider")
        
        # Search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.join(models.ServiceProvider, UsersRegistration.user_id == models.ServiceProvider.sp_id).filter(
                or_(
                    UsersRegistration.name.ilike(search_pattern),
                    UsersRegistration.email.ilike(search_pattern),
                    models.ServiceProvider.speciality.ilike(search_pattern),
                    models.ServiceProvider.clinic_name.ilike(search_pattern)
                )
            )

        total_count = query.count()
        total_pages = ceil(total_count / page_size) if total_count > 0 else 1
        offset = (page - 1) * page_size
        
        users = query.order_by(UsersRegistration.created_at.desc()).offset(offset).limit(page_size).all()
        
        # Build response objects
        sp_list = []
        stats = {"pending": 0, "approved": 0, "declined": 0, "blocked": 0, "active": 0}
        
        # Global stats (for summary)
        stats["pending"] = db.query(models.ServiceProvider).filter(models.ServiceProvider.status == "pending").count()
        stats["approved"] = db.query(models.ServiceProvider).filter(models.ServiceProvider.status == "approved").count()
        stats["declined"] = db.query(models.ServiceProvider).filter(models.ServiceProvider.status == "declined").count()
        stats["blocked"] = db.query(models.ServiceProvider).filter(models.ServiceProvider.status == "blocked").count()
        stats["active"] = db.query(UsersRegistration).filter(
            UsersRegistration.role == "service_provider", 
            UsersRegistration.is_active == True
        ).count()

        for user in users:
            sp_profile = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == user.user_id).first()
            if not sp_profile:
                continue
                
            service_count = db.query(Service).filter(Service.service_provider_id == user.user_id).count()
            appointment_count = db.query(Appointment).filter(Appointment.providerId == user.user_id).count()
            
            sp_list.append(schemas.AdminSPDetails(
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
                sp_status=sp_profile.status,
                clinic_name=sp_profile.clinic_name,
                speciality=sp_profile.speciality,
                location=sp_profile.location,
                has_fcm_token=bool(user.fcm_token),
                total_services=service_count,
                total_appointments=appointment_count
            ))

        return schemas.AdminSPListResponse(
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            providers=sp_list,
            total_pending=stats["pending"],
            total_approved=stats["approved"],
            total_declined=stats["declined"],
            total_blocked=stats["blocked"],
            total_active_users=stats["active"]
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in admin_get_sp_list: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Assemble SP list failed")


# ----------------- Admin: Get specific SP Full Details -----------------
@router.get(
    "/admin/{sp_id}",
    response_model=schemas.AdminSPFullDetails,
    summary="[ADMIN] Deep Detail SP View",
    description="Full inspection of an SP including full FCM tokens and profile history."
)
def admin_get_sp_details(
    sp_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    try:
        role = current_user["role"] if isinstance(current_user, dict) else current_user.role
        if role != "admin":
             raise HTTPException(status_code=403, detail="Admin access required")
             
        user = db.query(UsersRegistration).filter(
            UsersRegistration.user_id == sp_id,
            UsersRegistration.role == "service_provider"
        ).first()
        
        if not user:
            raise HTTPException(status_code=404, detail="Service provider user record not found")
            
        sp_profile = db.query(models.ServiceProvider).filter(models.ServiceProvider.sp_id == sp_id).first()
        if not sp_profile:
             raise HTTPException(status_code=404, detail="Service provider profile not found")

        service_count = db.query(Service).filter(Service.service_provider_id == sp_id).count()
        appointment_count = db.query(Appointment).filter(Appointment.providerId == sp_id).count()

        return schemas.AdminSPFullDetails(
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
            sp_status=sp_profile.status,
            clinic_name=sp_profile.clinic_name,
            speciality=sp_profile.speciality,
            location=sp_profile.location,
            has_fcm_token=bool(user.fcm_token),
            fcm_token=user.fcm_token, # Admin gets the full token
            total_services=service_count,
            total_appointments=appointment_count,
            description=sp_profile.description,
            experience=sp_profile.experience,
            clinic_image_path=sp_profile.clinic_image_path,
            latitude=sp_profile.latitude,
            longitude=sp_profile.longitude
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in admin_get_sp_details: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="SP detail aggregation failed")


# ----------------- Admin: Smart Toggle Service Provider Status -----------------
@router.post(
    "/admin/{sp_id}/toggle-active",
    summary="[ADMIN] Toggle User Account (Active/Inactive)",
    description="Intelligently switches the base account status (is_active) for the SP."
)
def admin_toggle_sp_active(
    sp_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    try:
        role = current_user["role"] if isinstance(current_user, dict) else current_user.role
        if role != "admin":
             raise HTTPException(status_code=403, detail="Admin access required")
             
        user = db.query(UsersRegistration).filter(
            UsersRegistration.user_id == sp_id,
            UsersRegistration.role == "service_provider"
        ).first()
        
        if not user:
            raise HTTPException(status_code=404, detail="Service provider not found")
            
        user.is_active = not user.is_active
        db.commit()
        db.refresh(user)
        
        status_text = "Active" if user.is_active else "Deactivated/Blocked"
        return {"message": f"Service provider {user.name} is now {status_text}", "is_active": user.is_active}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Toggle error: {e}")
        raise HTTPException(status_code=500, detail="Toggle failed")