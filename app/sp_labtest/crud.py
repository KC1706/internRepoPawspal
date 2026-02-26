"""
SP Lab Test CRUD Operations
───────────────────────────
Logic for managing lab tests, SP pricing, and order items.
"""

import logging
from uuid import UUID
from typing import List, Optional, Dict
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import or_

from app.sp_labtest.models import LabTest, ServiceProviderLabTest, LabOrderItem

logger = logging.getLogger(__name__)


def create_lab_test(db: Session, data: dict, creator_id: Optional[UUID] = None) -> LabTest:
    """
    Creates a new lab test definition.
    If creator_id is None, it's considered a system-base test.
    """
    is_base = creator_id is None
    test = LabTest(
        name=data["name"],
        code=data.get("code"),
        description=data.get("description"),
        category=data.get("category"),
        is_base=is_base,
        created_by_id=creator_id
    )
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


def get_lab_test_by_id(db: Session, test_id: UUID) -> Optional[LabTest]:
    """Retrieves a single lab test definition by ID."""
    return db.query(LabTest).filter(LabTest.id == test_id).first()


def get_lab_tests_for_sp(db: Session, sp_id: UUID) -> List[Dict]:
    """
    Returns all base tests plus custom tests created by this SP.
    Includes the SP's specific price for each test if set.
    """
    # Performance: Fetch all relevant tests in one query
    tests = db.query(LabTest).filter(
        or_(
            LabTest.is_base == True,
            LabTest.created_by_id == sp_id
        )
    ).order_by(LabTest.is_base.desc(), LabTest.name).all()

    # Performance: Fetch all prices for this SP in one query
    prices = db.query(ServiceProviderLabTest).filter(
        ServiceProviderLabTest.sp_id == sp_id
    ).all()
    
    price_map = {p.lab_test_id: p.price for p in prices}

    result = []
    for test in tests:
        result.append({
            "test": test,
            "price": price_map.get(test.id)
        })
    
    return result


def set_lab_test_price(db: Session, sp_id: UUID, test_id: UUID, price: float) -> ServiceProviderLabTest:
    """
    Sets or updates the price an SP charges for a specific test.
    """
    # Check if price entry already exists
    price_entry = db.query(ServiceProviderLabTest).filter(
        ServiceProviderLabTest.sp_id == sp_id,
        ServiceProviderLabTest.lab_test_id == test_id
    ).first()

    if price_entry:
        price_entry.price = price
    else:
        price_entry = ServiceProviderLabTest(
            sp_id=sp_id,
            lab_test_id=test_id,
            price=price
        )
        db.add(price_entry)
    
    db.commit()
    db.refresh(price_entry)
    return price_entry


def add_items_to_order(db: Session, order_id: UUID, sp_id: UUID, test_ids: List[UUID]) -> List[LabOrderItem]:
    """
    Adds multiple tests to a lab order, capturing the SP's current price for each.
    """
    # Performance: Fetch all tests and prices in bulk
    prices = db.query(ServiceProviderLabTest).filter(
        ServiceProviderLabTest.sp_id == sp_id,
        ServiceProviderLabTest.lab_test_id.in_(test_ids)
    ).all()
    
    price_map = {p.lab_test_id: p.price for p in prices}
    
    # Also fetch the tests to ensure they exist (and for basic test info if needed)
    # Actually, we mostly need the prices. If a test doesn't have a price set, we might default to 0
    # or raise an error. The user wants "each sp may put this diff price".
    
    items = []
    for tid in test_ids:
        price = price_map.get(tid, 0.0) # Default to 0 if not set
        item = LabOrderItem(
            order_id=order_id,
            lab_test_id=tid,
            price_at_order=price
        )
        db.add(item)
        items.append(item)
    
    db.commit()
    return items


def get_order_items(db: Session, order_id: UUID) -> List[LabOrderItem]:
    """
    Fetches all tests associated with an order.
    """
    return db.query(LabOrderItem).options(
        selectinload(LabOrderItem.test)
    ).filter(LabOrderItem.order_id == order_id).all()
