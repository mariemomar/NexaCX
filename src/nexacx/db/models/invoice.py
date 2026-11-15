from sqlalchemy import Column, String, ForeignKey, DateTime, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from src.nexacx.db.models import Base

class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True)
    
    invoice_number = Column(String, nullable=False, unique=True)
    status = Column(String, default="draft", nullable=False)  # draft, issued, paid, void
    total_amount = Column(Numeric(10, 2), nullable=False, default=0.00)
    due_date = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    tenant = relationship("Tenant")
    customer = relationship("Customer")
    order = relationship("Order")
    payment_transactions = relationship("PaymentTransaction" , back_populates="invoice" , cascade="all, delete-orphan")
    refunds = relationship("Refund" , back_populates="invoice" , cascade="all, delete-orphan" )