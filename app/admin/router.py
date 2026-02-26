from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from .schemas import Subscription, SubscriptionCreate
from .models import Subscription as SubscriptionModel
from app.config.database import get_db
from app.authentication.models import UsersRegistration as User
from app.core.dependencies import get_current_user
from typing import List, Optional
from app.config.settings import settings
from app.admin import models
from app.admin.models import AuditLog
from sqlalchemy import desc



router = APIRouter(prefix="/Subscriptions", tags=["Subscriptions"])
logs_router = APIRouter(prefix="/admin", tags=["Logs"])

# Get all subscriptions (admin only)
@router.get("/api/admin/subscriptions", response_model=List[Subscription])
def get_subscriptions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Check admin credentials
    if not (isinstance(current_user, dict) and current_user.get("role") == "admin" and current_user.get("user_id") == "admin_id"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    
    subscriptions = db.query(SubscriptionModel).all()
    # Convert UUID to string for each subscription
    result = []
    for sub in subscriptions:
        sub_dict = sub.__dict__.copy()
        if "id" in sub_dict and sub_dict["id"] is not None:
            sub_dict["id"] = str(sub_dict["id"])
        result.append(Subscription.model_validate(sub_dict))
    return result

# Create a new subscription (admin only)
@router.post("/api/admin/subscriptions")
def create_subscription(subscription: SubscriptionCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Check admin credentials
    if not (isinstance(current_user, dict) and current_user.get("role") == "admin" and current_user.get("user_id") == "admin_id"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")

    existing = db.query(SubscriptionModel).filter(SubscriptionModel.name.ilike(subscription.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Subscription plan name must be unique.")
    db_subscription = SubscriptionModel(**subscription.dict())
    db.add(db_subscription)
    db.commit()
    db.refresh(db_subscription)
    return {"message": "Plan created successfully", "id": str(db_subscription.id)}

# Update a subscription (admin only)
@router.put("/api/admin/subscriptions/{subscription_id}", response_model=Subscription)
def update_subscription(subscription_id: str, subscription: SubscriptionCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Check admin credentials
    if not (isinstance(current_user, dict) and current_user.get("role") == "admin" and current_user.get("user_id") == "admin_id"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    db_subscription = db.query(SubscriptionModel).filter(SubscriptionModel.id == subscription_id).first()
    if not db_subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    for key, value in subscription.dict().items():
        setattr(db_subscription, key, value)
    db.commit()
    db.refresh(db_subscription)
    
    # Convert UUID to string for response
    sub_dict = db_subscription.__dict__.copy()
    if "id" in sub_dict and sub_dict["id"] is not None:
        sub_dict["id"] = str(sub_dict["id"])
    return Subscription.model_validate(sub_dict)

# Delete a subscription (admin only)
@router.delete("/api/admin/subscriptions/{subscription_id}")
def delete_subscription(subscription_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Check admin credentials
    if not (isinstance(current_user, dict) and current_user.get("role") == "admin" and current_user.get("user_id") == "admin_id"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    db_subscription = db.query(SubscriptionModel).filter(SubscriptionModel.id == subscription_id).first()
    if not db_subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    db.delete(db_subscription)
    db.commit()
    return {"message": f"{db_subscription.name} deleted successfully"}


@logs_router.get(
    "/audit-logs",
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Audit Logs",
    description="""
    Retrieves a paginated list of audit logs for system-wide activity tracking.
    
    **Filters:**
    - `actor_role`: Filter by role (e.g., 'admin', 'service_provider', 'pet_owner')
    - `action`: Partial match on action name (e.g., 'approve')
    - `email`: Partial match on actor email
    
    **Performance:**
    - Results are ordered by `created_at` descending (newest first).
    - Database columns are indexed for fast filtering.
    """,
    responses={
        200: {
            "description": "Successful retrieval of logs",
            "content": {
                "application/json": {
                    "example": {
                        "total": 100,
                        "page": 1,
                        "limit": 20,
                        "data": [
                            {
                                "id": "uuid...",
                                "action": "approve_sp",
                                "actor_email": "admin@example.com",
                                "details": {"sp_name": "John Doe"},
                                "created_at": "2024-01-01T12:00:00Z"
                            }
                        ]
                    }
                }
            }
        },
        403: {"description": "Forbidden: Requires Admin privileges"},
        500: {"description": "Internal Server Error"}
    }
)
def get_audit_logs(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    actor_role: Optional[str] = Query(None, description="Filter by user role"),
    action: Optional[str] = Query(None, description="Filter by action name"),
    email: Optional[str] = Query(None, description="Filter by actor email"),
    db: Session = Depends(get_db),
    # Only superadmin or admin should access this
    current_user: User = Depends(get_current_user) 
):
    """
    Get paginated audit logs with optional filters.
    """
    try:
        # Verify Admin Role
        if not (isinstance(current_user, dict) and current_user.get("role") in ["admin", "superadmin"]):
             # Should ideally check validation in Depends, but existing code does manual check often.
             # Let's support both dict and object access just in case
             role = current_user.get("role") if isinstance(current_user, dict) else getattr(current_user, "role", None)
             if role not in ["admin", "superadmin"]:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    
        query = db.query(models.AuditLog)
        
        if actor_role:
            query = query.filter(models.AuditLog.actor_role == actor_role)
        if action:
            query = query.filter(models.AuditLog.action.ilike(f"%{action}%"))
        if email:
            query = query.filter(models.AuditLog.actor_email.ilike(f"%{email}%"))
            
        total = query.count()
        
        logs = query.order_by(desc(models.AuditLog.created_at))\
                    .offset((page - 1) * limit)\
                    .limit(limit)\
                    .all()
                    
        return {
            "total": total,
            "page": page,
            "limit": limit,
            "data": logs
        }
    except HTTPException:
        raise
    except Exception as e:
        # Log the error internally but return a generic 500 to client
        # logger.error(f"Error fetching audit logs: {e}") # Ensure logger is imported if used
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve audit logs")
