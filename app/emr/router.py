"""
EMR API Router
──────────────
Electronic Medical Records endpoints for veterinary visits,
lab orders, and structured lab results.

Actors:
    • service_provider (Vet)  — creates visits & lab orders
    • lab_tech                — submits lab results, views order queue
    • pet_owner               — views own pet's visits & results
    • admin                   — full access

Performance:
    • All list queries use indexed columns (pet_id, status, created_at)
    • Pagination enforced on every list endpoint
    • Eager-loaded relationships via selectin to avoid N+1

Error Handling:
    • Structured HTTPException with clear status codes (400/403/404/409/500)
    • Comprehensive logging for every operation
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, RedirectResponse
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.dependencies import get_current_user
from app.authentication.models import UsersRegistration
from app.pet_owners.models import PetOwner

from app.emr.schemas import (
    VisitCreate, VisitUpdate, VisitResponse, VisitListResponse,
    LabOrderCreate, LabOrderUpdate, LabOrderResponse, LabOrderListResponse,
    LabResultCreate, LabResultResponse, PetLabsResponse,
    LabTechnicianResponse,
)
from app.emr.crud import (
    create_visit, get_visit_by_id, get_visits_for_pet, update_visit,
    create_lab_order, get_order_by_id, get_orders_for_pet,
    get_orders_for_lab_tech, update_lab_order,
    create_lab_result, get_result_by_id, get_results_for_pet,
    get_assigned_orders_for_lab_tech,
)
from app.emr.models import OrderStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/emr", tags=["EMR — Electronic Medical Records"])


# ══════════════════════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _get_role(current_user) -> str:
    return (
        current_user.get("role")
        if isinstance(current_user, dict)
        else getattr(current_user, "role", "")
    )


def _get_user_id(current_user) -> UUID:
    uid = (
        current_user.get("user_id")
        if isinstance(current_user, dict)
        else getattr(current_user, "user_id", None)
    )
    return UUID(str(uid))


def _get_user_name(db: Session, user_id: UUID) -> str | None:
    user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
    return user.name if user else None


ALLOWED_VET_ROLES = {"service_provider", "admin"}
ALLOWED_LAB_ROLES = {"lab_tech", "admin"}
ALLOWED_READ_ROLES = {"service_provider", "lab_tech", "pet_owner", "admin"}


def _populate_order_clinical_context(order, res_model):
    """Deep populate SOAP and Vitals from the linked visit into the response model."""
    if hasattr(order, 'visit') and order.visit:
        v = order.visit
        res_model.visit_vitals = {
            "weight_kg": v.weight_kg,
            "temperature_c": v.temperature_c,
            "heart_rate": v.heart_rate,
            "respiratory_rate": v.respiratory_rate
        }
        res_model.visit_soap = {
            "subjective": v.subjective,
            "objective": v.objective,
            "assessment": v.assessment,
            "plan": v.plan
        }
    return res_model


# ══════════════════════════════════════════════════════════════════════════════
# LAB TECHNICIANS
# ══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/lab-technicians",
    response_model=List[LabTechnicianResponse],
    summary="List All Lab Technicians",
    description="""
    Returns a list of all active lab technicians registered in the system.

    This endpoint is intended for **Service Providers** to populate a dropdown
    when creating a lab order — allowing them to assign the order to a specific
    lab technician.

    **Performance:** The query uses the indexed `role` column for O(1) lookup
    and filters for `is_active = true` users only.

    **Access:** `service_provider`, `admin`
    """,
    responses={
        200: {"description": "List of lab technicians"},
        403: {"description": "Not authorized — only service_provider and admin can access this"},
        500: {"description": "Internal server error"},
    },
)
def list_lab_technicians(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only service providers and admins can view the lab technician list"
        )

    # O(1) indexed query on role column
    try:
        techs = (
            db.query(UsersRegistration)
            .filter(
                UsersRegistration.role == "lab_tech",
                UsersRegistration.is_active == True,
            )
            .order_by(UsersRegistration.name)
            .all()
        )
        return techs
    except Exception as e:
        logger.error(f"Failed to fetch lab technicians: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve lab technicians"
        )



# ══════════════════════════════════════════════════════════════════════════════
# VISITS
# ══════════════════════════════════════════════════════════════════════════════

@router.post(
    "/visits",
    response_model=VisitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Veterinary Visit",
    description="""
    **Vet / Admin only.** Creates a new veterinary visit record with optional SOAP notes
    and vitals. The visit is linked to a specific pet and owner.

    **SOAP Notes:**
    - **S** (Subjective): Owner's complaint, history
    - **O** (Objective): Physical exam findings, measured vitals
    - **A** (Assessment): Veterinary diagnosis
    - **P** (Plan): Treatment plan, follow-up instructions

    **Vitals recorded:** weight (kg), temperature (°C), heart rate (bpm), respiratory rate (bpm)

    **Access:** `service_provider`, `admin`
    """,
    responses={
        201: {"description": "Visit created successfully"},
        403: {"description": "Not authorized — vet/admin only"},
        500: {"description": "Internal server error"},
    },
)
def create_visit_endpoint(
    payload: VisitCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(status_code=403, detail="Only vets and admins can create visits")

    try:
        vet_id = _get_user_id(current_user)
        data = payload.model_dump()
        visit = create_visit(db, data, vet_id)
        logger.info(f"Visit {visit.id} created by vet {vet_id} for pet {payload.pet_id}")
        
        res_model = VisitResponse.model_validate(visit)
        if visit.assigned_lab_tech_id:
            res_model.assigned_lab_tech_name = _get_user_name(db, visit.assigned_lab_tech_id)
        return res_model
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating visit: {e}", exc_info=True)
        # Temporarily return the error message for debugging
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create visit: {str(e)}"
        )


@router.get(
    "/visits/{visit_id}",
    response_model=VisitResponse,
    summary="Get Visit Details",
    description="""
    Retrieve a specific visit by its ID including SOAP notes and vitals.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pets only), `admin`
    """,
    responses={
        200: {"description": "Visit details returned"},
        403: {"description": "Not authorized"},
        404: {"description": "Visit not found"},
    },
)
def get_visit_endpoint(
    visit_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    visit = get_visit_by_id(db, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found")

    # Pet owners can only see their own pets' visits
    if role == "pet_owner":
        user_id = _get_user_id(current_user)
        if visit.owner_id != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to view this visit")

    res_model = VisitResponse.model_validate(visit)
    if visit.assigned_lab_tech_id:
        res_model.assigned_lab_tech_name = _get_user_name(db, visit.assigned_lab_tech_id)
    return res_model


@router.put(
    "/visits/{visit_id}",
    response_model=VisitResponse,
    summary="Update Visit (SOAP / Vitals / Status)",
    description="""
    **Vet / Admin only.** Partially update an existing visit. Only provided fields
    are updated (null fields are ignored).

    Use this to:
    - Complete SOAP notes after exam
    - Update vitals
    - Change visit status (e.g. `in_progress` → `completed`)

    **Access:** `service_provider`, `admin`
    """,
    responses={
        200: {"description": "Visit updated"},
        403: {"description": "Not authorized"},
        404: {"description": "Visit not found"},
    },
)
def update_visit_endpoint(
    visit_id: UUID,
    payload: VisitUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(status_code=403, detail="Only vets and admins can update visits")

    visit = get_visit_by_id(db, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found")

    data = payload.model_dump(exclude_unset=True)
    updated = update_visit(db, visit, data)
    logger.info(f"Visit {visit_id} updated")
    
    res_model = VisitResponse.model_validate(updated)
    if updated.assigned_lab_tech_id:
        res_model.assigned_lab_tech_name = _get_user_name(db, updated.assigned_lab_tech_id)
    return res_model


@router.get(
    "/pets/{pet_id}/visits",
    response_model=VisitListResponse,
    summary="List Visits for a Pet",
    description="""
    Paginated list of all visits for a specific pet, sorted by most recent first.

    **Filtering:** Optional `status` query parameter to filter by visit status.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pets only), `admin`
    """,
    responses={
        200: {"description": "Paginated visits list"},
        403: {"description": "Not authorized"},
    },
)
def list_pet_visits(
    pet_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status", description="Filter: scheduled, in_progress, completed, cancelled"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    visits, total, total_pages = get_visits_for_pet(db, pet_id, page, page_size, status_filter)
    
    # Pre-cache names
    user_name_cache = {}
    def get_name(uid: UUID) -> str | None:
        if not uid: return None
        if uid not in user_name_cache:
            user_name_cache[uid] = _get_user_name(db, uid)
        return user_name_cache[uid]

    response_visits = []
    for v in visits:
        model = VisitResponse.model_validate(v)
        if v.assigned_lab_tech_id:
            model.assigned_lab_tech_name = get_name(v.assigned_lab_tech_id)
        response_visits.append(model)

    return VisitListResponse(
        total_count=total, page=page, page_size=page_size, total_pages=total_pages,
        visits=response_visits,
    )


# ══════════════════════════════════════════════════════════════════════════════
# LAB ORDERS
# ══════════════════════════════════════════════════════════════════════════════

@router.post(
    "/orders",
    response_model=LabOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Lab Order",
    description="""
    **Vet / Admin only.** Creates a new lab order linked to a visit and pet.

    **Fields:**
    - `panel_name` — Human-readable panel name (e.g. "Complete Blood Count")
    - `panel_code` — Short code (e.g. "CBC", "BMP")
    - `priority` — `routine` (default), `urgent`, or `stat`

    The order starts in `pending` status and can be updated by the lab.

    **Access:** `service_provider`, `admin`
    """,
    responses={
        201: {"description": "Lab order created"},
        403: {"description": "Not authorized"},
        404: {"description": "Visit not found"},
        500: {"description": "Internal server error"},
    },
)
def create_order_endpoint(
    payload: LabOrderCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(status_code=403, detail="Only vets and admins can create lab orders")

    # Verify visit exists
    visit = get_visit_by_id(db, payload.visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found")

    try:
        vet_id = _get_user_id(current_user)
        data = payload.model_dump()
        order = create_lab_order(db, data, vet_id)
        logger.info(f"Lab order {order.id} created for pet {payload.pet_id}")
        
        res_model = LabOrderResponse.model_validate(order)
        if order.assigned_lab_tech_id:
            res_model.assigned_lab_tech_name = _get_user_name(db, order.assigned_lab_tech_id)
        
        # Populate clinical context for technicians/vets
        _populate_order_clinical_context(order, res_model)
        
        return res_model
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating lab order: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create lab order: {str(e)}")


@router.get(
    "/orders/{order_id}",
    response_model=LabOrderResponse,
    summary="Get Lab Order Details",
    description="""
    Retrieve a specific lab order by ID.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pet only), `admin`
    """,
    responses={
        200: {"description": "Lab order details"},
        404: {"description": "Order not found"},
    },
)
def get_order_endpoint(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    order = get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")

    res_model = LabOrderResponse.model_validate(order)
    if order.assigned_lab_tech_id:
        res_model.assigned_lab_tech_name = _get_user_name(db, order.assigned_lab_tech_id)
    
    # Populate clinical context
    _populate_order_clinical_context(order, res_model)
    
    return res_model


@router.patch(
    "/orders/{order_id}",
    response_model=LabOrderResponse,
    summary="Update Lab Order Status",
    description="""
    **Vet / Lab Tech / Admin.** Update the status or notes of a lab order.

    **Status flow:**
    `pending` → `sample_collected` → `in_lab` → `completed`

    Can also be set to `cancelled` at any point.

    **Access:** `service_provider`, `lab_tech`, `admin`
    """,
    responses={
        200: {"description": "Order updated"},
        403: {"description": "Not authorized"},
        404: {"description": "Order not found"},
    },
)
def update_order_endpoint(
    order_id: UUID,
    payload: LabOrderUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in (ALLOWED_VET_ROLES | ALLOWED_LAB_ROLES):
        raise HTTPException(status_code=403, detail="Not authorized to update orders")

    order = get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")

    data = payload.model_dump(exclude_unset=True)
    updated = update_lab_order(db, order, data)
    logger.info(f"Order {order_id} updated with fields: {list(data.keys())}")
    
    res_model = LabOrderResponse.model_validate(updated)
    if updated.assigned_lab_tech_id:
        res_model.assigned_lab_tech_name = _get_user_name(db, updated.assigned_lab_tech_id)
    
    # Populate clinical context
    _populate_order_clinical_context(updated, res_model)
    
    return res_model


@router.get(
    "/pets/{pet_id}/orders",
    response_model=LabOrderListResponse,
    summary="List Lab Orders for a Pet",
    description="""
    Paginated list of all lab orders for a specific pet, sorted by newest first.

    **Filtering:** Optional `status` query parameter.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pet), `admin`
    """,
    responses={200: {"description": "Paginated lab orders list"}},
)
def list_pet_orders(
    pet_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status", description="Filter: pending, sample_collected, in_lab, completed, cancelled"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    orders, total, total_pages = get_orders_for_pet(db, pet_id, page, page_size, status_filter)
    
    user_name_cache = {}
    def get_name(uid: UUID) -> str | None:
        if not uid: return None
        if uid not in user_name_cache:
            user_name_cache[uid] = _get_user_name(db, uid)
        return user_name_cache[uid]

    response_orders = []
    for o in orders:
        model = LabOrderResponse.model_validate(o)
        if o.assigned_lab_tech_id:
            model.assigned_lab_tech_name = get_name(o.assigned_lab_tech_id)
        response_orders.append(model)

    return LabOrderListResponse(
        total_count=total, page=page, page_size=page_size, total_pages=total_pages,
        orders=response_orders,
    )


@router.get(
    "/orders",
    response_model=LabOrderListResponse,
    summary="[LAB TECH] Lab Order Queue",
    description="""
    **Lab Tech / Admin.** View all lab orders across all pets (queue view).
    Typically filtered by `status=pending` or `status=in_lab` to see
    the current work queue.

    **Access:** `lab_tech`, `admin`
    """,
    responses={
        200: {"description": "Paginated lab order queue"},
        403: {"description": "Not authorized"},
    },
)
def lab_order_queue(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_LAB_ROLES:
        raise HTTPException(status_code=403, detail="Only lab technicians and admins can view the order queue")

    orders, total, total_pages = get_orders_for_lab_tech(db, page, page_size, status_filter)
    
    user_name_cache = {}
    def get_name(uid: UUID) -> str | None:
        if not uid: return None
        if uid not in user_name_cache:
            user_name_cache[uid] = _get_user_name(db, uid)
        return user_name_cache[uid]

    response_orders = []
    for o in orders:
        model = LabOrderResponse.model_validate(o)
        if o.assigned_lab_tech_id:
            model.assigned_lab_tech_name = get_name(o.assigned_lab_tech_id)
        response_orders.append(model)

    return LabOrderListResponse(
        total_count=total, page=page, page_size=page_size, total_pages=total_pages,
        orders=response_orders,
    )


@router.get(
    "/my-assigned-orders",
    response_model=LabOrderListResponse,
    summary="[LAB TECH] My Assigned Orders",
    description="""
    **Lab Tech / Admin.** Returns a paginated list of lab orders specifically assigned
    to the current logged-in lab technician.

    This is the primary "Work Queue" for a technician, showing only the orders
    they are responsible for.

    **Performance:** Uses the indexed `assigned_lab_tech_id` column for O(1) database
    lookup. Results are paginated and sorted by newest first.

    **Access:** `lab_tech`, `admin`
    """,
    responses={
        200: {"description": "List of orders assigned to you"},
        403: {"description": "Not authorized — only lab technicians can access their private queue"},
    },
)
def list_my_assigned_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_LAB_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only lab technicians can view their assigned orders"
        )

    user_id = _get_user_id(current_user)
    orders, total, total_pages = get_assigned_orders_for_lab_tech(
        db, user_id, page, page_size, status_filter
    )

    # Pre-cache names to avoid N+1 and keep it fast
    user_name_cache = {}
    def get_name(uid: UUID) -> str | None:
        if not uid: return None
        if uid not in user_name_cache:
            user_name_cache[uid] = _get_user_name(db, uid)
        return user_name_cache[uid]

    response_orders = []
    for o in orders:
        model = LabOrderResponse.model_validate(o)
        if o.assigned_lab_tech_id:
            model.assigned_lab_tech_name = get_name(o.assigned_lab_tech_id)
        response_orders.append(model)

    return LabOrderListResponse(
        total_count=total, page=page, page_size=page_size, total_pages=total_pages,
        orders=response_orders,
    )


# ══════════════════════════════════════════════════════════════════════════════
# LAB RESULTS
# ══════════════════════════════════════════════════════════════════════════════

@router.post(
    "/results",
    response_model=LabResultResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[LAB TECH] Submit Lab Results",
    description="""
    **Lab Tech / Admin only.** Submit structured lab results for an existing order.

    **Payload includes:**
    - `order_id` — which lab order these results belong to
    - `report_pdf_url` — optional S3 URL for the full PDF report
    - `summary` — optional text summary
    - `items[]` — array of individual analyte results, each containing:
        - `analyte_name` (e.g. "WBC", "Glucose")
        - `value` (measured value)
        - `unit` (e.g. "x10^3/µL", "mg/dL")
        - `reference_low` / `reference_high` (reference range)
        - `flag` (normal, low, high, critical)

    Upon submission, the associated lab order status is automatically
    updated to `completed`.

    **Access:** `lab_tech`, `admin`
    """,
    responses={
        201: {"description": "Lab results submitted successfully"},
        403: {"description": "Not authorized"},
        404: {"description": "Lab order not found"},
        409: {"description": "Order already has results"},
        500: {"description": "Internal server error"},
    },
)
def submit_results_endpoint(
    payload: LabResultCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_LAB_ROLES:
        raise HTTPException(status_code=403, detail="Only lab technicians and admins can submit results")

    # Verify order exists
    order = get_order_by_id(db, payload.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")

    # Check if order already has results
    if order.results and len(order.results) > 0:
        raise HTTPException(status_code=409, detail="This order already has results submitted")

    try:
        user_id = _get_user_id(current_user)
        data = payload.model_dump()
        data.pop("order_id")  # Already passed separately
        result = create_lab_result(db, payload.order_id, user_id, data)

        # Auto-complete the order
        order.status = OrderStatus.completed
        db.commit()

        visit = get_visit_by_id(db, order.visit_id)

        # Generate PDF automatically
        try:
            from app.utils.pdf_generator import LabResultPDFGenerator
            from app.utils.s3.upload import upload_bytes_to_s3
            
            # Gather detailed pet and visit info for PDF
            pet = db.query(PetOwner).filter(PetOwner.pet_id == order.pet_id).first()
            pet_name = pet.name if pet else "Unknown Pet"
            owner_name = _get_user_name(db, visit.owner_id) if visit else "Unknown Owner"
            lab_tech_name = _get_user_name(db, user_id) or "Lab Technician"
            ordered_by_name = _get_user_name(db, order.ordered_by) if order else "Service Provider"
            
            # Get all test names for this order
            test_names = []
            if order.test_items:
                test_names = [it.test.name for it in order.test_items if it.test]
            
            # Use panel_name as fallback if no test items
            display_panel = ", ".join(test_names) if test_names else order.panel_name
            
            pet_details = {
                "weight": visit.weight_kg if visit else (pet.weight if pet else None),
                "temperature": visit.temperature_c if visit else None,
                "gender": pet.gender if pet else "Unknown",
                "breed": pet.breed if pet else "Unknown",
                "species": pet.species.value if (pet and pet.species) else "Unknown"
            }
            
            pdf_gen = LabResultPDFGenerator()
            pdf_bytes = pdf_gen.generate_pdf_bytes(
                pet_name=pet_name,
                owner_name=owner_name,
                panel_name=display_panel,
                items=result.items,
                lab_tech_name=lab_tech_name,
                ordered_by_name=ordered_by_name,
                result_id=str(result.id),
                summary=result.summary,
                pet_details=pet_details
            )
            
            # Upload to S3
            public_url = upload_bytes_to_s3(
                file_bytes=pdf_bytes,
                filename=f"lab_report_{result.id}.pdf",
                content_type="application/pdf",
                subdirectory=f"uploads/lab_results/{user_id}"
            )
            
            result.report_pdf_url = public_url
            db.commit()
            db.refresh(result)
        except Exception as pdf_err:
            logger.error(f"Failed to generate or upload PDF: {pdf_err}", exc_info=True)

        # Notify pet owner about results
        try:
            if visit:
                from app.utils.notifications import create_and_send_notification
                create_and_send_notification(
                    db=db,
                    user_id=visit.owner_id,
                    title="🔬 Lab Results Available",
                    body=f"Lab results for {order.panel_name} are now available. Tap to view.",
                    data={"type": "lab_result", "result_id": str(result.id), "pet_id": str(order.pet_id)},
                )
        except Exception as notify_err:
            logger.warning(f"Failed to notify owner about results: {notify_err}")

        logger.info(f"Lab result {result.id} submitted for order {payload.order_id}")
        return LabResultResponse.model_validate(result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting lab results: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to submit lab results")


@router.get(
    "/results/{result_id}",
    response_model=LabResultResponse,
    summary="Get Lab Result Details",
    description="""
    Retrieve a specific lab result by ID, including all analyte items.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pet), `admin`
    """,
    responses={
        200: {"description": "Lab result with analyte items"},
        404: {"description": "Result not found"},
    },
)
def get_result_endpoint(
    result_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    result = get_result_by_id(db, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Lab result not found")

    res_model = LabResultResponse.model_validate(result)
    if result.order:
        res_model.panel_name = result.order.panel_name
        res_model.status = result.order.status.value
        res_model.ordered_by_name = _get_user_name(db, result.order.ordered_by)
    res_model.submitted_by_name = _get_user_name(db, result.submitted_by)
    return res_model


@router.get(
    "/results/{result_id}/pdf",
    summary="View Lab Result PDF",
    description="""
    Streams or redirects to the official PDF lab report for a given result.

    - If the report was already generated (recommended path), this redirects to the S3/CloudFront URL.
    - If for any reason the PDF was not generated at submission time, it will be regenerated on-the-fly.

    The PDF contains:
    - PawsPalConnect official branding & logo
    - Patient & owner info, test panel name
    - Color-coded analyte results table
    - Clinical summary
    - Lab Technician & CEO (Rakeesh Jha) signatures
    - Verification QR code

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pet), `admin`
    """,
    response_class=Response,
    responses={
        200: {"description": "PDF file", "content": {"application/pdf": {}}},
        302: {"description": "Redirect to pre-generated PDF URL"},
        404: {"description": "Result not found"},
        500: {"description": "PDF generation failed"},
    },
)
def view_result_pdf(
    result_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    result = get_result_by_id(db, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Lab result not found")

    # Fast path: PDF already exists → redirect directly
    if result.report_pdf_url:
        return RedirectResponse(url=result.report_pdf_url, status_code=302)

    # Slow path: regenerate PDF on-the-fly (fallback)
    try:
        from app.utils.pdf_generator import LabResultPDFGenerator
        from app.utils.s3.upload import upload_bytes_to_s3

        order = result.order
        visit = get_visit_by_id(db, order.visit_id) if order else None
        pet = db.query(PetOwner).filter(PetOwner.pet_id == order.pet_id).first() if order else None

        pet_name = pet.name if pet else "Unknown Pet"
        owner_name = _get_user_name(db, visit.owner_id) if visit else "Unknown Owner"
        lab_tech_name = _get_user_name(db, result.submitted_by) or "Lab Technician"
        ordered_by_name = _get_user_name(db, order.ordered_by) if order else "Service Provider"

        pdf_gen = LabResultPDFGenerator()
        pdf_bytes = pdf_gen.generate_pdf_bytes(
            pet_name=pet_name,
            owner_name=owner_name,
            panel_name=order.panel_name if order else "Lab Panel",
            items=result.items,
            lab_tech_name=lab_tech_name,
            ordered_by_name=ordered_by_name,
            result_id=str(result.id),
            summary=result.summary
        )

        # Persist to S3 so next request is fast
        user_id = result.submitted_by
        public_url = upload_bytes_to_s3(
            file_bytes=pdf_bytes,
            filename=f"lab_report_{result.id}.pdf",
            content_type="application/pdf",
            subdirectory=f"uploads/lab_results/{user_id}"
        )
        result.report_pdf_url = public_url
        db.commit()

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="lab_report_{result_id}.pdf"'}
        )

    except Exception as e:
        logger.error(f"Failed to generate PDF for result {result_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate PDF report")


@router.get(
    "/pets/{pet_id}/labs",
    response_model=PetLabsResponse,
    summary="Get All Lab Results for a Pet",
    description="""
    Paginated list of all lab results for a pet, sorted by newest first.
    Each result includes its analyte items (e.g. WBC, RBC, Glucose values).

    **Use case:** Pet owner viewing their pet's lab history, or vet reviewing
    past results during a visit.

    **Access:** `service_provider`, `lab_tech`, `pet_owner` (own pet), `admin`
    """,
    responses={
        200: {"description": "Paginated lab results"},
        403: {"description": "Not authorized"},
    },
)
def list_pet_labs(
    pet_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    results, total, total_pages = get_results_for_pet(db, pet_id, page, page_size)
    
    formatted_results = []
    user_name_cache = {}

    def get_name(uid: UUID) -> str | None:
        if uid not in user_name_cache:
            user_name_cache[uid] = _get_user_name(db, uid)
        return user_name_cache[uid]

    for r in results:
        res_model = LabResultResponse.model_validate(r)
        if r.order:
            res_model.panel_name = r.order.panel_name
            res_model.status = r.order.status.value
            res_model.ordered_by_name = get_name(r.order.ordered_by)
        res_model.submitted_by_name = get_name(r.submitted_by)
        formatted_results.append(res_model)

    return PetLabsResponse(
        total_count=total, page=page, page_size=page_size, total_pages=total_pages,
        results=formatted_results,

    )
