from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID
from datetime import datetime, timedelta, timezone
import logging
from app.config.settings import settings
from app.config.database import get_db
from app.authentication.schemas import FirebaseLoginRequest, FirebaseRegisterRequest, UserResponse, AdminLogin, AdminTokenResponse, FCMTokenUpdate
from app.authentication.crud import get_or_create_user, get_user_by_id, get_user_by_email, block_user, unblock_user, store_refresh_token
from app.authentication.firebase_utils import resolve_role
from app.utils.auth import create_access_token, create_refresh_token
from app.core.dependencies import get_current_user, get_firebase_token_from_header, require_role, ADMIN_UUID
from app.authentication.models import UsersRegistration
from app.service_providers.crud import create_service_provider_from_user
from app.utils.notifications import notify_admin_new_sp_signup

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/authentication", tags=["authentication"])

@router.post("/firebase-register")
def firebase_register(
    payload: FirebaseRegisterRequest,
    db: Session = Depends(get_db),
    firebase_token: dict = Depends(get_firebase_token_from_header)
):
    try:
        logger.info(f"Firebase registration attempt: role={payload.role}, mobile={payload.mobile}")
        
        # Use firebase_token from Authorization header (already verified)
        email = firebase_token["email"]
        # Try payload name first, then 'name'/'display_name'/'displayName' from token
        name = payload.name or firebase_token.get("name") or firebase_token.get("display_name") or firebase_token.get("displayName") or ""
        logger.info(f"Firebase token verified for: email={email}, name={name}")

        role = resolve_role(email, payload.role)
        logger.info(f"Role resolved to: {role}")

        user = get_or_create_user(db, email, name, role, payload.mobile)
        logger.info(f"User created/retrieved: user_id={user.user_id}, email={email}, role={role}, mobile={user.mobile}")

        # Ensure Service Provider record exists if role is SP
        if user.role == "service_provider":
            create_service_provider_from_user(db, user)
            # Notify Admins about new SP
            notify_admin_new_sp_signup(db, user.name or "New SP", user.user_id)

        # Lab Tech: requires admin approval before accessing the system
        if user.role == "lab_tech":
            user.is_active = False
            db.commit()
            db.refresh(user)
            from app.utils.notifications import notify_admins
            notify_admins(
                db=db,
                title="🔬 New Lab Technician Registration",
                body=f"{user.name or 'A new user'} ({user.email}) registered as Lab Technician and is pending approval.",
                data={"type": "lab_tech_pending", "user_id": str(user.user_id)}
            )

        access_token = create_access_token({
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role
        })
        
        refresh_token, ref_exp = create_refresh_token({"sub": str(user.user_id)})
        store_refresh_token(db, refresh_token, user.user_id, ref_exp)
        logger.info(f"Registration successful: user_id={user.user_id}")

        return {
            "message": "User registered successfully",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "user_id": str(user.user_id),
                "email": user.email,
                "role": user.role,
                "mobile": user.mobile
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in firebase_register: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")


# Alias for mobile app compatibility
@router.post("/register")
def register(
    payload: FirebaseRegisterRequest,
    db: Session = Depends(get_db),
    firebase_token: dict = Depends(get_firebase_token_from_header)
):
    """Alias endpoint for /firebase-register"""
    return firebase_register(payload, db, firebase_token)


@router.post("/firebase-login")
def firebase_login(
    payload: FirebaseLoginRequest,
    background_tasks: BackgroundTasks,  # Added
    db: Session = Depends(get_db),
    firebase_token: dict = Depends(get_firebase_token_from_header)
):
    try:
        logger.info("Firebase login attempt started")
        
        # Use firebase_token from Authorization header (already verified)
        email = firebase_token["email"]
        # Try payload name first, then 'name'/'display_name'/'displayName' from token
        name = payload.name or firebase_token.get("name") or firebase_token.get("display_name") or firebase_token.get("displayName") or ""
        
        # User exists check
        user = get_user_by_email(db, email)
        
        if not user:
            logger.warning(f"User not found for email: {email}")
            raise HTTPException(status_code=401, detail="User not registered. Please register first.")

        # --- Self-Healing Data Sync ---
        is_modified = False
        
        # Sync Name: if missing/empty in DB but provided in payload/token
        if name and (not user.name or user.name.strip() == ""):
            user.name = name
            is_modified = True
            logger.info(f"Self-healing: Updated missing name for {user.user_id}")

        # Sync Mobile: if missing in DB but provided in payload
        if payload.mobile and not user.mobile:
            user.mobile = payload.mobile
            is_modified = True
            logger.info(f"Self-healing: Updated missing mobile for {user.user_id}")

        if is_modified:
            db.add(user)
            db.commit()
            db.refresh(user)

        logger.info(f"User found for email: {email}, user_id: {user.user_id}")

        # Lab Tech: block login if not yet approved by admin
        if user.role == "lab_tech" and not user.is_active:
            logger.warning(f"Unapproved lab tech login attempt: {user.user_id}")
            raise HTTPException(
                status_code=403,
                detail="Your Lab Technician account is pending admin approval. Please wait for approval."
            )
        
        # Ensure Service Provider record exists if role is SP (safety check)
        if user.role == "service_provider":
            create_service_provider_from_user(db, user)
        
        access_token = create_access_token({
            "sub": str(user.user_id),
            "email": user.email,
            "role": user.role
        })
        
        refresh_token, ref_exp = create_refresh_token({"sub": str(user.user_id)})
        store_refresh_token(db, refresh_token, user.user_id, ref_exp)

        # Trigger Profile Check
        background_tasks.add_task(_check_profile_completeness_task, user.user_id, user.role)

        logger.info(f"Login successful for user: {email}")
        return {
            "message": "Login successful",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "user_id": str(user.user_id),
                "email": user.email,
                "role": user.role,
                "mobile": user.mobile
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in firebase_login: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error occurred")


def _check_profile_completeness_task(user_id: UUID, role: str):
    """Background task to check profile and encourage completion."""
    try:
        from app.config.database import SessionLocal
        from app.pet_owners.models import PetOwner
        from app.utils.notifications import create_and_send_notification
        
        db = SessionLocal()
        try:
            if role == "pet_owner":
                # Check if they have any pets
                pet_count = db.query(PetOwner).filter(PetOwner.owner_id == user_id).count()
                if pet_count == 0:
                    create_and_send_notification(
                        db=db,
                        user_id=user_id,
                        title="🐶 Add Your First Pet!",
                        body="Welcome! Add your pet's details to start finding services and matches.",
                        data={"type": "complete_profile", "screen": "add_pet"}
                    )
                else:
                    # Check if they have a profile photo (UserRegistration)
                    # We need to query User again or pass data. Let's query.
                    # Skipping for now to keep it simple: Just "Add Pet" is the highest value.
                    pass
                    
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Profile check task error: {e}")



# Alias for mobile app compatibility
@router.post("/login")
def login(
    payload: FirebaseLoginRequest,
    db: Session = Depends(get_db),
    firebase_token: dict = Depends(get_firebase_token_from_header)
):
    """Alias endpoint for /firebase-login"""
    return firebase_login(payload, db, firebase_token)


@router.get("/search-users", response_model=list[UserResponse])
def search_users(
    name: str = Query(None, min_length=1, description="Prefix search for name (autocomplete)"),
    mobile: str = Query(None, description="Exact match for mobile number"),
    user_id: UUID = Query(None, description="Exact match for user ID"),
    role: str = Query(None, description="Filter by role"),
    limit: int = Query(10, ge=1, le=50, description="Max results to return (default 10)"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    Search users with autocomplete-style performance.
    
    **Optimization**:
    - Uses prefix matching for `name` (`Starts With`) instead of full scan (`Contains`).
    - Enforces a `limit` to restrict result size (Default: 10).
    - Perfect for dropdown autocompletes.
    """
    try:
        query = db.query(UsersRegistration)

        if name:
            # "Starts with" search is index-friendly and much faster than %like%
            query = query.filter(UsersRegistration.name.ilike(f"{name}%"))
        
        if mobile:
            query = query.filter(UsersRegistration.mobile == mobile)
        
        if user_id:
            query = query.filter(UsersRegistration.user_id == user_id)
        
        if role:
            query = query.filter(UsersRegistration.role == role)

        # Apply limit to ensure fast response even with many matches
        results = query.limit(limit).all()
        return results

    except Exception as e:
        logger.error(f"Error searching users: {str(e)}", exc_info=True)
        # Return empty list on error for smoother UI experience, or 500 if critical
        # Assuming UI prefers empty list on search fail vs crash
        raise HTTPException(status_code=500, detail="Search operation failed.")


# --- Profile endpoint ---
@router.get("/profile", response_model=UserResponse)
def get_profile(current_user=Depends(get_current_user)):
    return current_user


# --- Block user (admin only) ---
@router.post("/block-user")
def block_user_endpoint(
    user_id: UUID = Query(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user.get("role") if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Only admin can block users.")

    user = block_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found or already blocked")
    return {"message": f"User {user.name} blocked successfully"}


# --- Unblock user (admin only) ---
@router.post("/unblock-user")
def unblock_user_endpoint(
    user_id: UUID = Query(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    role = current_user.get("role") if isinstance(current_user, dict) else current_user.role
    if role != "admin":
        raise HTTPException(status_code=403, detail="Only admin can unblock users.")

    user = unblock_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found or already active")
    return {"message": f"User {user.name} unblocked successfully"}


# --- Deactivate account ---
@router.post("/deactivate-account")
def deactivate_account(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    user = get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Account already deactivated")
    user.is_active = False
    db.commit()
    return {"message": "Your account has been deactivated successfully."}


# --- Reactivate account ---
@router.post("/reactivate-account")
def reactivate_account(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    user = get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_active:
        raise HTTPException(status_code=400, detail="Account is already active")
    user.is_active = True
    db.commit()
    return {"message": "Your account has been reactivated successfully."}


# --- Debug token endpoint ---
@router.post("/debug-token")
def debug_token(
    firebase_token: dict = Depends(get_firebase_token_from_header)
):
    """
    Debug endpoint to inspect the Firebase token content.
    This helps verify what's in the token.
    """
    firebase_info = firebase_token.get("firebase", {})
    sign_in_provider = firebase_info.get("sign_in_provider", "unknown")
    
    return {
        "status": "Token verified successfully",
        "sign_in_provider": sign_in_provider,  # NEW: Shows login method
        "token_content": {
            "uid": firebase_token.get("uid"),
            "email": firebase_token.get("email"),
            "name": firebase_token.get("name"),
            "email_verified": firebase_token.get("email_verified"),
            "firebase": firebase_token.get("firebase"),
            "aud": firebase_token.get("aud"),
            "iss": firebase_token.get("iss"),
            "iat": firebase_token.get("iat"),
            "exp": firebase_token.get("exp"),
        }
    }
    
@router.post("/admin-login")
def admin_login(
    credentials: AdminLogin, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    if credentials.email != settings.ADMIN_EMAIL or credentials.password != settings.ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Create access token with complete payload (use ADMIN_UUID for proper UUID compatibility)
    # For Admin, create a long-lived access token (e.g., 10 years) to avoid refresh token issues
    # since Admin UUID doesn't exist in users_registration table (FK violation)
    expires_delta = timedelta(days=3650)  
    access_token = create_access_token({
        "sub": str(ADMIN_UUID),
        "email": credentials.email,
        "role": "admin",
        "name": "Admin"
    }, expires_delta=expires_delta)
    
    # Intentionally skipping refresh token for Admin to avoid FK constraint error

    # Audit Log
    from app.utils.audit import log_action_task
    background_tasks.add_task(
        log_action_task,
        action="admin_login",
        entity_type="system",
        entity_id="admin_login",
        actor_id=ADMIN_UUID,
        actor_email=credentials.email,
        actor_role="admin",
        details={
            "status": "success"
        }
    )
    
    return {
        "message": "Admin login successful",
        "access_token": access_token,
        "refresh_token": None,  # No refresh token for admin
        "token_type": "bearer"
    }

@router.post("/admin-logout", status_code=status.HTTP_200_OK)
def admin_logout(
    current_user: dict = Depends(require_role("admin"))
):
    """
    Logout admin. Client should delete the access token.
    """
    return {"message": "Logged out successfully"}


@router.post("/fcm-token", status_code=status.HTTP_200_OK)
def update_fcm_token(
    payload: FCMTokenUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    Update the FCM token for the current user to enable push notifications.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    user = get_user_by_id(db, user_id)
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user.fcm_token = payload.fcm_token
    db.commit()
    
    return {"message": "FCM token updated successfully"}


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Logout endpoint for Service Providers and Pet Owners.
    Revokes all refresh tokens for the user.
    Client should also delete local access/refresh tokens.
    """
    from app.authentication.crud import revoke_all_user_tokens
    
    # Get user info
    if isinstance(current_user, dict):
        # Admin - redirect to admin-logout
        raise HTTPException(status_code=400, detail="Use /admin-logout for admin users")
    
    user_id = current_user.user_id
    role = current_user.role
    
    # Only allow SP, PO and Lab Tech
    if role not in ("service_provider", "pet_owner", "lab_tech"):
        raise HTTPException(status_code=403, detail="This endpoint is for service providers, pet owners, and lab technicians only")
    
    # Revoke all refresh tokens (single fast query)
    revoke_all_user_tokens(db, user_id)
    
    return {"message": "Logged out successfully"}
