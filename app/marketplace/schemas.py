from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from .models import MarketplaceCategory, OrderStatus

class ItemBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    category: MarketplaceCategory
    breed: Optional[str] = None
    age: Optional[str] = None

class ItemCreate(ItemBase):
    image_path: Optional[str] = None

class ItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    category: Optional[MarketplaceCategory] = None
    breed: Optional[str] = None
    age: Optional[str] = None
    image_path: Optional[str] = None
    is_available: Optional[bool] = None

class ItemResponse(ItemBase):
    id: UUID
    sp_id: UUID
    sp_name: Optional[str] = None
    image_path: Optional[str] = None
    image_url: Optional[str] = None 
    is_available: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class OrderItemResponse(BaseModel):
    item_id: UUID
    price_at_purchase: float
    # We can include item name for convenience in response
    item_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class OrderResponse(BaseModel):
    id: UUID
    user_id: UUID
    total_amount: float
    status: OrderStatus
    created_at: datetime
    items: List[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)

class CheckoutRequest(BaseModel):
    item_ids: List[UUID]
