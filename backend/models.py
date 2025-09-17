"""
Database models for NLP Order Chatbot
SQLAlchemy models with Pydantic integration
"""

from sqlalchemy import (
    Column, String, Text, DateTime, Boolean, DECIMAL, 
    ForeignKey, ARRAY, JSON, func
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
import uuid

Base = declarative_base()

class Customer(Base):
    __tablename__ = "customers"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    phone = Column(String(20))
    telegram_user_id = Column(String(50), unique=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    orders = relationship("Order", back_populates="customer")

class Product(Base):
    __tablename__ = "products"
    
    sku = Column(String(100), primary_key=True)
    name = Column(String(255), nullable=False)
    price = Column(DECIMAL(10, 2), nullable=False)
    aliases = Column(ARRAY(String), default=[])
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

class Order(Base):
    __tablename__ = "orders"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"))
    order_display_id = Column(String(20), unique=True, nullable=False)
    status = Column(String(50), nullable=False, default="pending")
    
    # Order details
    customer_name = Column(String(255), nullable=False)
    phone = Column(String(20))
    items_text = Column(Text, nullable=False)  # JSON string of items
    locker_name = Column(String(255), nullable=False)
    locker_address = Column(Text, nullable=False)
    
    # Pricing
    total_amount = Column(DECIMAL(10, 2), nullable=False)
    
    # Payment tracking
    payment_reference = Column(String(255))
    payment_verified = Column(Boolean, default=False)
    payment_verified_at = Column(DateTime)
    payment_verified_by = Column(String(255))
    
    # Fulfillment tracking
    waybill_number = Column(String(255))
    waybill_added_at = Column(DateTime)
    waybill_added_by = Column(String(255))
    pudo_drop_date = Column(DateTime)
    
    # Generated content
    formatted_order_form = Column(Text)
    
    # Meta fields
    raw_telegram_message = Column(JSON)
    confidence_score = Column(DECIMAL(3, 2), default=0.0)
    
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    customer = relationship("Customer", back_populates="orders")

# Pydantic models for API validation
class CustomerCreate(BaseModel):
    name: str
    phone: Optional[str] = None
    telegram_user_id: Optional[str] = None

class CustomerResponse(BaseModel):
    id: str
    name: str
    phone: Optional[str]
    telegram_user_id: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class ProductCreate(BaseModel):
    sku: str
    name: str
    price: float
    aliases: List[str] = []

class ProductResponse(BaseModel):
    sku: str
    name: str
    price: float
    aliases: List[str]
    
    class Config:
        from_attributes = True

class OrderItem(BaseModel):
    sku: str
    qty: int
    name: Optional[str] = None
    price: Optional[float] = None

class LockerInfo(BaseModel):
    name: str
    suburb: str
    province: str

class OrderExtraction(BaseModel):
    customer_name: str
    phone: Optional[str] = None
    items: List[OrderItem]
    locker: LockerInfo
    confidence: float = 0.0

class OrderCreate(BaseModel):
    customer_name: str
    phone: Optional[str]
    items: List[OrderItem]
    locker_name: str
    locker_address: str
    total_amount: float
    raw_telegram_message: Dict[str, Any]
    formatted_order_form: str

class OrderResponse(BaseModel):
    id: str
    order_display_id: str
    customer_name: str
    phone: Optional[str]
    status: str
    items_text: str
    locker_name: str
    locker_address: str
    total_amount: float
    payment_reference: Optional[str]
    payment_verified: bool
    waybill_number: Optional[str]
    formatted_order_form: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class PaymentVerification(BaseModel):
    payment_reference: str

class WaybillUpdate(BaseModel):
    waybill_number: str