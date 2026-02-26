"""
EMR CRUD Operations
───────────────────
Database access layer for visits, lab orders, and lab results.
Optimized for index-backed O(log n) queries.
"""

from math import ceil
from uuid import UUID
from typing import Optional, List
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import desc

from app.emr.models import (
    Visit, VisitStatus,
    LabOrder, OrderStatus, OrderPriority,
    LabResult, LabResultItem, ResultFlag,
)


# ─────────────────────────────────────────────────
# Visits
# ─────────────────────────────────────────────────

def create_visit(db: Session, data: dict, vet_id: UUID) -> Visit:
    visit = Visit(vet_id=vet_id, **data)
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return visit


def get_visit_by_id(db: Session, visit_id: UUID) -> Optional[Visit]:
    return db.query(Visit).filter(Visit.id == visit_id).first()


def get_visits_for_pet(
    db: Session, pet_id: UUID,
    page: int = 1, page_size: int = 20,
    status_filter: Optional[str] = None,
):
    query = db.query(Visit).filter(Visit.pet_id == pet_id)
    if status_filter:
        query = query.filter(Visit.status == status_filter)
    total = query.count()
    total_pages = ceil(total / page_size) if total > 0 else 1
    visits = query.order_by(desc(Visit.visit_date)).offset((page - 1) * page_size).limit(page_size).all()
    return visits, total, total_pages


def update_visit(db: Session, visit: Visit, data: dict) -> Visit:
    for key, val in data.items():
        if val is not None:
            setattr(visit, key, val)
    db.commit()
    db.refresh(visit)
    return visit


# ─────────────────────────────────────────────────
# Lab Orders
# ─────────────────────────────────────────────────

def create_lab_order(db: Session, data: dict, ordered_by: UUID) -> LabOrder:
    # Map string priority to enum
    test_ids = data.pop("test_ids", [])
    priority_str = data.pop("priority", "routine")
    try:
        priority = OrderPriority(priority_str)
    except ValueError:
        priority = OrderPriority.routine

    order = LabOrder(ordered_by=ordered_by, priority=priority, **data)
    db.add(order)
    db.flush() # Ensure order.id is available

    if test_ids:
        from app.sp_labtest.crud import add_items_to_order
        add_items_to_order(db, order.id, ordered_by, test_ids)

    db.commit()
    db.refresh(order)
    return order


def get_order_by_id(db: Session, order_id: UUID) -> Optional[LabOrder]:
    return db.query(LabOrder).options(
        selectinload(LabOrder.test_items)
    ).filter(LabOrder.id == order_id).first()


def get_orders_for_pet(
    db: Session, pet_id: UUID,
    page: int = 1, page_size: int = 20,
    status_filter: Optional[str] = None,
):
    query = db.query(LabOrder).filter(LabOrder.pet_id == pet_id)
    if status_filter:
        query = query.filter(LabOrder.status == status_filter)
    total = query.count()
    total_pages = ceil(total / page_size) if total > 0 else 1
    orders = (
        query.options(selectinload(LabOrder.test_items))
        .order_by(desc(LabOrder.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return orders, total, total_pages


def get_orders_for_lab_tech(
    db: Session,
    page: int = 1, page_size: int = 20,
    status_filter: Optional[str] = None,
):
    """Get all lab orders (for lab tech queue view)."""
    query = db.query(LabOrder)
    if status_filter:
        query = query.filter(LabOrder.status == status_filter)
    total = query.count()
    total_pages = ceil(total / page_size) if total > 0 else 1
    orders = (
        query.options(selectinload(LabOrder.test_items))
        .order_by(desc(LabOrder.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return orders, total, total_pages


def get_assigned_orders_for_lab_tech(
    db: Session, tech_id: UUID,
    page: int = 1, page_size: int = 20,
    status_filter: Optional[str] = None,
):
    """Get orders specifically assigned to a certain lab technician (O(1) indexed)."""
    query = db.query(LabOrder).filter(LabOrder.assigned_lab_tech_id == tech_id)
    if status_filter:
        query = query.filter(LabOrder.status == status_filter)
    
    total = query.count()
    total_pages = ceil(total / page_size) if total > 0 else 1
    orders = (
        query.options(selectinload(LabOrder.test_items))
        .order_by(desc(LabOrder.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return orders, total, total_pages


def update_lab_order(db: Session, order: LabOrder, data: dict) -> LabOrder:
    """Update lab order fields from a dict."""
    for key, val in data.items():
        if val is not None:
            if key == "status":
                try:
                    val = OrderStatus(val)
                except ValueError:
                    continue
            setattr(order, key, val)
    db.commit()
    db.refresh(order)
    return order


# ─────────────────────────────────────────────────
# Lab Results
# ─────────────────────────────────────────────────

def create_lab_result(db: Session, order_id: UUID, submitted_by: UUID, data: dict) -> LabResult:
    items_data = data.pop("items", [])
    result = LabResult(order_id=order_id, submitted_by=submitted_by, **data)
    db.add(result)
    db.flush()  # Get result.id before adding items

    for item_data in items_data:
        flag_str = item_data.pop("flag", "normal")
        try:
            flag = ResultFlag(flag_str)
        except ValueError:
            flag = ResultFlag.normal
        item = LabResultItem(result_id=result.id, flag=flag, **item_data)
        db.add(item)

    db.commit()
    db.refresh(result)
    return result


def get_result_by_id(db: Session, result_id: UUID) -> Optional[LabResult]:
    return db.query(LabResult).filter(LabResult.id == result_id).first()


def get_results_for_pet(
    db: Session, pet_id: UUID,
    page: int = 1, page_size: int = 20,
):
    """Get all lab results for a pet via join through orders."""
    query = (
        db.query(LabResult)
        .join(LabOrder, LabResult.order_id == LabOrder.id)
        .filter(LabOrder.pet_id == pet_id)
    )
    total = query.count()
    total_pages = ceil(total / page_size) if total > 0 else 1
    results = query.order_by(desc(LabResult.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    return results, total, total_pages
