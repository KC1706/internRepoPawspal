from sqlalchemy.orm import Session
from uuid import UUID
from .models import Item, Order, OrderItem, OrderStatus
from .schemas import ItemCreate, ItemUpdate
from typing import List, Optional

def create_item(db: Session, item: ItemCreate, sp_id: UUID, image_path: Optional[str] = None):
    item_data = item.model_dump()
    if image_path:
        item_data["image_path"] = image_path
        
    db_item = Item(
        **item_data,
        sp_id=sp_id
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

def get_items(db: Session, skip: int = 0, limit: int = 100, category: Optional[str] = None):
    query = db.query(Item).filter(Item.is_available == True)
    if category:
        query = query.filter(Item.category == category)
    return query.offset(skip).limit(limit).all()

def get_item_by_id(db: Session, item_id: UUID):
    return db.query(Item).filter(Item.id == item_id).first()

def get_sp_items(db: Session, sp_id: UUID):
    return db.query(Item).filter(Item.sp_id == sp_id).all()

def update_item(db: Session, item_id: UUID, item_update: ItemUpdate):
    db_item = get_item_by_id(db, item_id)
    if not db_item:
        return None
    
    update_data = item_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_item, key, value)
    
    db.commit()
    db.refresh(db_item)
    return db_item

def delete_item(db: Session, item_id: UUID, user_id: UUID, role: str):
    db_item = get_item_by_id(db, item_id)
    if not db_item:
        return False
    
    # Ownership or Admin check
    if role.lower() not in ["admin", "superadmin"] and db_item.sp_id != user_id:
        return False
    
    db.delete(db_item)
    db.commit()
    return True

def create_order(db: Session, user_id: UUID, item_ids: List[UUID]):
    # Verify all items are available
    items = db.query(Item).filter(Item.id.in_(item_ids), Item.is_available == True).all()
    if len(items) != len(item_ids):
        return None
    
    total_amount = sum(item.price for item in items)
    db_order = Order(
        user_id=user_id,
        total_amount=total_amount,
        status=OrderStatus.PENDING
    )
    db.add(db_order)
    db.flush() # Get order ID
    
    for item in items:
        order_item = OrderItem(
            order_id=db_order.id,
            item_id=item.id,
            price_at_purchase=item.price
        )
        db.add(order_item)
        # Mark item as unavailable (Sold)
        item.is_available = False
    
    db.commit()
    db.refresh(db_order)
    return db_order

def get_all_orders(db: Session):
    return db.query(Order).all()

def get_user_orders(db: Session, user_id: UUID):
    return db.query(Order).filter(Order.user_id == user_id).all()
