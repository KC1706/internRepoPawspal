import enum
from sqlalchemy import Column, String, Boolean, ForeignKey, Integer, DECIMAL, Enum, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from app.config.database import Base

class MarketplaceCategory(str, enum.Enum):
    PETS = "Pets"
    FOOD = "Food"
    ACCESSORIES = "Accessories"

class OrderStatus(str, enum.Enum):
    PENDING = "Pending"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"

class Item(Base):
    __tablename__ = "marketplace_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sp_id = Column(UUID(as_uuid=True), ForeignKey("service_providers.sp_id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(String(1000))
    price = Column(DECIMAL(10, 2), nullable=False)
    category = Column(Enum(MarketplaceCategory, name="marketplace_category", create_type=False), nullable=False, index=True)
    image_path = Column(String(500)) # S3 Key
    is_available = Column(Boolean, default=True)
    
    # Specific for Pets (optional based on category)
    breed = Column(String(100))
    age = Column(String(50))
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    service_provider = relationship("app.service_providers.models.ServiceProvider")

class Order(Base):
    __tablename__ = "marketplace_orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users_registration.user_id"), nullable=False, index=True)
    total_amount = Column(DECIMAL(10, 2), nullable=False)
    status = Column(Enum(OrderStatus, name="order_status", create_type=False), default=OrderStatus.PENDING, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user = relationship("app.authentication.models.UsersRegistration")
    items = relationship("OrderItem", back_populates="order")

class OrderItem(Base):
    __tablename__ = "marketplace_order_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_orders.id"), nullable=False)
    item_id = Column(UUID(as_uuid=True), ForeignKey("marketplace_items.id"), nullable=False)
    price_at_purchase = Column(DECIMAL(10, 2), nullable=False)
    
    # Relationships
    order = relationship("Order", back_populates="items")
    item = relationship("Item")
