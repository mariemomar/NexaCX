import uuid

from sqlalchemy import Column, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, relationship

from src.nexacx.db.models.knowledge import KnowledgeDocument

from .base import Base


class Tenant(Base):
    __tablename__ = "tenants"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True, nullable=False)
    name = Column(String(255), unique=True, index=True, nullable=False)
    status = Column(String(50), index=True, nullable=False)

    # --- Added Widget Key ---
    widget_key = Column(
        String, 
        unique=True, 
        index=True, 
        nullable=False, 
        default=lambda: f"wk_{uuid.uuid4().hex}"
    )

    # Relationship to User model
    users = relationship("User", back_populates="tenant")
    # Relationship to Customer model
    customers = relationship("Customer", back_populates="tenant")
    orders = relationship("Order" , back_populates="tenant")
    invoices = relationship("Invoice" , back_populates="tenant")
    payment_transactions = relationship("PaymentTransaction" , back_populates="tenant" , cascade="all, delete-orphan")
    refunds = relationship("Refund" , back_populates="tenant" ,cascade="all, delete-orphan")

    knowledge_documents: Mapped[list["KnowledgeDocument"]] = relationship(
    "KnowledgeDocument",
    back_populates="tenant",
    cascade="all, delete-orphan",
    passive_deletes=True,
)

