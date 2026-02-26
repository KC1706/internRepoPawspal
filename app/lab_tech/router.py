"""
Lab Technician Management Router
─────────────────────────────────
Admin-only endpoints for managing lab technician accounts.

Lab technicians register via the standard /authentication/register endpoint
with role="lab_tech". They are created with is_active=False and require
admin approval before they can access the system.

Endpoints:
    GET  /lab-tech/pending              — List pending (unapproved) lab techs
    GET  /lab-tech/all                  — List all lab techs (any status)
    POST /lab-tech/{user_id}/approve    — Approve a pending lab tech
    POST /lab-tech/{user_id}/reject     — Reject (delete) a pending lab tech
"""

from math import ceil
from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.config.database import get_db
from app.core.dependencies import get_current_user
from app.authentication.models import UsersRegistration
from app.lab_tech.schemas import (
    LabTechSummary,
    LabTechListResponse,
    LabTechActionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/lab-tech", tags=["Lab Technician Management"])


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _require_admin(current_user) -> None:
    """Fast O(1) admin guard — raises 403 if the caller is not an admin."""
    role = (
        current_user.get("role")
        if isinstance(current_user, dict)
        else getattr(current_user, "role", None)
    )
    if role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )


# ──────────────────────────────────────────────────────────────────────────────
# GET /lab-tech/pending
# ──────────────────────────────────────────────────────────────────────────────

@router.get(
    "/pending",
    response_model=LabTechListResponse,
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] List Pending Lab Technicians",
    description="""
    **Admin-only endpoint** to retrieve lab technicians awaiting approval.

    Returns only `lab_tech` users whose `is_active` flag is `false`
    (i.e. they have registered but not yet been approved by an admin).

    **Features:**
    - Paginated response with configurable page size
    - Search by name, email, or mobile
    - Sorted by newest registration first

    **Performance:** Uses indexed columns (`role`, `is_active`, `created_at`) for O(log n) query.
    """,
    responses={
        200: {"description": "Paginated list of pending lab technicians"},
        403: {"description": "Caller is not an admin"},
        500: {"description": "Database or server error"},
    },
)
def get_pending_lab_techs(
    page: int = Query(1, ge=1, description="Page number (starts from 1)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    search: str | None = Query(None, description="Search by name, email, or mobile"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    try:
        query = db.query(UsersRegistration).filter(
            UsersRegistration.role == "lab_tech",
            UsersRegistration.is_active == False,  # noqa: E712 — SQLAlchemy requires ==
        )

        if search:
            term = f"%{search}%"
            query = query.filter(
                (UsersRegistration.name.ilike(term))
                | (UsersRegistration.email.ilike(term))
                | (UsersRegistration.mobile.ilike(term))
            )

        total_count = query.count()
        total_pages = ceil(total_count / page_size) if total_count > 0 else 1
        offset = (page - 1) * page_size

        users = (
            query.order_by(UsersRegistration.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        return LabTechListResponse(
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            lab_techs=[LabTechSummary.model_validate(u) for u in users],
        )

    except SQLAlchemyError as exc:
        logger.error(f"DB error listing pending lab techs: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve pending lab technicians",
        )


# ──────────────────────────────────────────────────────────────────────────────
# GET /lab-tech/all
# ──────────────────────────────────────────────────────────────────────────────

@router.get(
    "/all",
    response_model=LabTechListResponse,
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] List All Lab Technicians",
    description="""
    **Admin-only endpoint** to retrieve all lab technicians regardless of status.

    **Features:**
    - Paginated response
    - Optional search filter
    - Optional status filter (`active`, `pending`, or omit for all)
    - Sorted by newest first

    **Performance:** Uses indexed column `role` for fast filtering.
    """,
    responses={
        200: {"description": "Paginated list of all lab technicians"},
        403: {"description": "Caller is not an admin"},
        500: {"description": "Database or server error"},
    },
)
def get_all_lab_techs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: str | None = Query(None, description="Search by name, email, or mobile"),
    status_filter: str | None = Query(
        None,
        alias="status",
        description="Filter by status: 'active', 'pending', or omit for all",
    ),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    try:
        query = db.query(UsersRegistration).filter(
            UsersRegistration.role == "lab_tech"
        )

        if status_filter == "active":
            query = query.filter(UsersRegistration.is_active == True)   # noqa: E712
        elif status_filter == "pending":
            query = query.filter(UsersRegistration.is_active == False)  # noqa: E712

        if search:
            term = f"%{search}%"
            query = query.filter(
                (UsersRegistration.name.ilike(term))
                | (UsersRegistration.email.ilike(term))
                | (UsersRegistration.mobile.ilike(term))
            )

        total_count = query.count()
        total_pages = ceil(total_count / page_size) if total_count > 0 else 1
        offset = (page - 1) * page_size

        users = (
            query.order_by(UsersRegistration.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        return LabTechListResponse(
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            lab_techs=[LabTechSummary.model_validate(u) for u in users],
        )

    except SQLAlchemyError as exc:
        logger.error(f"DB error listing lab techs: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve lab technicians",
        )


# ──────────────────────────────────────────────────────────────────────────────
# POST /lab-tech/{user_id}/approve
# ──────────────────────────────────────────────────────────────────────────────

@router.post(
    "/{user_id}/approve",
    response_model=LabTechActionResponse,
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Approve a Lab Technician",
    description="""
    **Admin-only endpoint** to approve a pending lab technician.

    Sets `is_active = true` for the specified user, allowing them to log in
    and access the system. A push notification is sent to the lab tech
    confirming their approval.

    **Error Cases:**
    - 403 if caller is not admin
    - 404 if `user_id` is not a lab tech or does not exist
    - 409 if the lab tech is already active
    """,
    responses={
        200: {
            "description": "Lab technician approved successfully",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Lab technician Dr. Sarah approved successfully",
                        "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                        "is_active": True,
                    }
                }
            },
        },
        403: {"description": "Caller is not admin"},
        404: {"description": "Lab tech user not found"},
        409: {"description": "Lab tech already approved"},
        500: {"description": "Server error"},
    },
)
def approve_lab_tech(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    user = db.query(UsersRegistration).filter(
        UsersRegistration.user_id == user_id,
        UsersRegistration.role == "lab_tech",
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lab technician not found",
        )

    if user.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lab technician is already approved and active",
        )

    user.is_active = True
    db.commit()
    db.refresh(user)

    # Notify the lab tech of their approval
    try:
        from app.utils.notifications import create_and_send_notification
        create_and_send_notification(
            db=db,
            user_id=user.user_id,
            title="✅ Account Approved!",
            body="Your Lab Technician account has been approved. You can now log in and access the system.",
            data={"type": "lab_tech_approved"},
        )
    except Exception as exc:
        logger.warning(f"Failed to send approval notification to {user_id}: {exc}")

    logger.info(f"Lab tech {user_id} approved by admin")

    return LabTechActionResponse(
        message=f"Lab technician {user.name or user.email} approved successfully",
        user_id=user.user_id,
        is_active=True,
    )


# ──────────────────────────────────────────────────────────────────────────────
# POST /lab-tech/{user_id}/reject
# ──────────────────────────────────────────────────────────────────────────────

@router.post(
    "/{user_id}/reject",
    response_model=LabTechActionResponse,
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Reject a Lab Technician",
    description="""
    **Admin-only endpoint** to reject a pending lab technician.

    Deletes the user record entirely. This action is **irreversible**.
    The user would need to re-register if they want to try again.

    A push notification is sent to the lab tech before deletion
    (best-effort — if they have an FCM token).

    **Error Cases:**
    - 403 if caller is not admin
    - 404 if `user_id` is not a lab tech or does not exist
    """,
    responses={
        200: {
            "description": "Lab technician rejected and removed",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Lab technician rejected and removed",
                        "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                        "is_active": False,
                    }
                }
            },
        },
        403: {"description": "Caller is not admin"},
        404: {"description": "Lab tech user not found"},
        500: {"description": "Server error"},
    },
)
def reject_lab_tech(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    user = db.query(UsersRegistration).filter(
        UsersRegistration.user_id == user_id,
        UsersRegistration.role == "lab_tech",
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lab technician not found",
        )

    user_name = user.name or user.email

    # Best-effort notification before deletion
    try:
        from app.utils.notifications import create_and_send_notification
        create_and_send_notification(
            db=db,
            user_id=user.user_id,
            title="❌ Account Not Approved",
            body="Your Lab Technician registration was not approved. Please contact support for more information.",
            data={"type": "lab_tech_rejected"},
        )
    except Exception as exc:
        logger.warning(f"Failed to send rejection notification to {user_id}: {exc}")

    # Delete the user record
    db.delete(user)
    db.commit()

    logger.info(f"Lab tech {user_id} ({user_name}) rejected and deleted by admin")

    return LabTechActionResponse(
        message=f"Lab technician {user_name} rejected and removed",
        user_id=user_id,
        is_active=False,
    )
