from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from uuid import UUID, uuid5, NAMESPACE_DNS

from app.authentication.crud import get_user_by_id
from app.utils.auth import decode_jwt
from app.config.database import get_db
from app.config.firebase import verify_firebase_token

#security schema
bearer_scheme = HTTPBearer(auto_error=False)
firebase_bearer_scheme = HTTPBearer()

# Generate a deterministic UUID for admin (same UUID every time based on 'admin_id' seed)
ADMIN_SUB = "admin_id"
ADMIN_UUID = uuid5(NAMESPACE_DNS, "pawspal.admin.system")  # Deterministic admin UUID
ADMIN_USER = {
    "user_id": ADMIN_UUID,  # Now a proper UUID object
    "role": "admin",
    "name": "Admin",
    "email": "admin@example.com"
}

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None or credentials.credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization token missing"
        )

    token = credentials.credentials


    try:
        payload = decode_jwt(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    
    sub = payload.get("sub") or payload.get("user_id")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )

    
    try:
        user_id = UUID(sub)
        
        # Check if this is the admin UUID first (skip database lookup for admin)
        if user_id == ADMIN_UUID:
            return ADMIN_USER
        
        user = get_user_by_id(db, user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive"
            )

        return user

    except ValueError:
        # Handle legacy "admin_id" string format for backward compatibility
        if sub == ADMIN_SUB:
            return ADMIN_USER

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token user_id"
        )


def require_role(*allowed_roles):

    def _checker(user=Depends(get_current_user)):
        role = user["role"] if isinstance(user, dict) else user.role

        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden"
            )

        return user

    return _checker


def get_firebase_token_from_header(
    credentials: HTTPAuthorizationCredentials = Depends(firebase_bearer_scheme)
) -> dict:
    """
    Extract and verify Firebase ID token from Authorization header.
    Used by the Authorize button in Swagger UI for Firebase authentication endpoints.
    """
    token = credentials.credentials
    decoded_token = verify_firebase_token(token)
    if not decoded_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Firebase token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decoded_token
