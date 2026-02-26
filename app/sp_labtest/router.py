"""
SP Lab Test API Router
──────────────────────
Endpoints for Service Providers to manage their lab test offerings and prices.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.dependencies import get_current_user
from app.sp_labtest.schemas import (
    LabTestCreate, LabTestResponse, LabTestPriceUpdate, 
    LabTestPriceResponse, LabTestDetailsResponse
)
from app.sp_labtest.crud import (
    create_lab_test, get_lab_tests_for_sp, set_lab_test_price
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sp-labtest", tags=["SP Lab Test — Price List & Custom Tests"])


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


ALLOWED_VET_ROLES = {"service_provider", "admin"}
ALLOWED_READ_ROLES = {"service_provider", "lab_tech", "admin"}


# ══════════════════════════════════════════════════════════════════════════════
# ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/tests",
    response_model=List[LabTestDetailsResponse],
    summary="List Available Lab Tests for SP",
    description="""
    Returns a comprehensive list of laboratory tests available for the current Service Provider.
    
    **Includes:**
    - Standard base tests (system-wide)
    - Custom tests created by this Service Provider
    
    **Performance:** Uses optimized bulk fetching and in-memory mapping to provide test details 
    along with the SP's specific price in a single O(N) operation.
    
    **Access:** `service_provider`, `admin`
    """,
)
def list_available_tests(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only service providers and admins can access their lab test price list"
        )
    
    try:
        sp_id = _get_user_id(current_user)
        results = get_lab_tests_for_sp(db, sp_id)
        
        response = []
        for r in results:
            test = r["test"]
            price = r["price"]
            
            # Combine test data with price
            detail = LabTestDetailsResponse.model_validate(test)
            detail.price = price
            response.append(detail)
            
        return response
    except Exception as e:
        logger.error(f"Failed to fetch lab tests for SP: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve lab test list"
        )


@router.post(
    "/tests",
    response_model=LabTestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Custom Lab Test",
    description="""
    Allows a Service Provider to add a new lab test definition if it's missing from the standard list.
    
    **Payload:**
    - `name`: e.g., "Advanced Genetic Screen"
    - `code`: Optional short code
    - `description`: Detailed explanation for the owner and lab tech
    - `category`: e.g., "Molecular Biology"
    
    **Access:** `service_provider`, `admin`
    """,
)
def add_custom_test(
    payload: LabTestCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(status_code=403, detail="Only vets can create custom lab tests")

    try:
        sp_id = _get_user_id(current_user)
        data = payload.model_dump()
        price = data.pop("price", None)
        
        # Create the test definition
        test = create_lab_test(db, data, creator_id=sp_id)
        
        # If a price was provided, set it immediately
        if price is not None:
            set_lab_test_price(db, sp_id, test.id, price)
            
        logger.info(f"Custom lab test '{test.name}' created by SP {sp_id} with price {price}")
        return test
    except Exception as e:
        logger.error(f"Error creating custom test: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create custom lab test")


@router.patch(
    "/prices",
    response_model=LabTestPriceResponse,
    summary="Set/Update Test Price",
    description="""
    Updates the price for a specific lab test for the current Service Provider.
    This price will be captured when a lab order is created.
    
    **Access:** `service_provider`, `admin`
    """,
)
def update_test_price(
    payload: LabTestPriceUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_VET_ROLES:
        raise HTTPException(status_code=403, detail="Only vets can update their price list")

    try:
        sp_id = _get_user_id(current_user)
        price_entry = set_lab_test_price(db, sp_id, payload.lab_test_id, payload.price)
        
        # Hydrate for response
        res = LabTestPriceResponse.model_validate(price_entry)
        res.test_name = price_entry.test.name
        return res
    except Exception as e:
        logger.error(f"Error updating test price: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update test price")


@router.get(
    "/tests/{test_id}",
    response_model=LabTestResponse,
    summary="Get Detailed Lab Test Info",
    description="""
    Retrieve detailed information for a specific lab test (category, description, etc.).
    
    **Access:** `service_provider`, `lab_tech`, `admin`
    """,
)
def get_lab_test_details(
    test_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = _get_role(current_user)
    if role not in ALLOWED_READ_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")

    try:
        from app.sp_labtest.crud import get_lab_test_by_id
        test = get_lab_test_by_id(db, test_id)
        if not test:
            raise HTTPException(status_code=404, detail="Lab test not found")
        return test
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching lab test details: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
