from sqlalchemy import Column, String, ForeignKey, DateTime, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from src.nexacx.db.models import Base

class Order(Base):
    __tablename__ = "orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    
    status = Column(String, default="pending", nullable=False)  # e.g., pending, processing, completed, cancelled
    total_amount = Column(Numeric(10, 2), nullable=False, default=0.00)
    notes = Column(String, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    tenant = relationship("Tenant")
    customer = relationship("Customer" , back_populates="orders")
    tracking_events = relationship("OrderTrackingEvent", back_populates="order", cascade="all, delete-orphan")
    invoice = relationship("Invoice" , back_populates="order")
