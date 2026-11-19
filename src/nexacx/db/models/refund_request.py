import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from src.nexacx.db.models import Base , Tenant, Customer, Order, Invoice

from sqlalchemy.orm import Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RefundRequest(Base):
    __tablename__ = "refund_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Tenant & Customer isolation (adjust target table names if yours differ, e.g., "tenants", "customers")
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Optional links: invoice is primary for billing/payment context; order is optional
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("invoices.id", ondelete="SET NULL"),
        nullable=True,
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Request details
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Workflow & permission gate (`writing:billing` required for human approval/execution)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_approval",  # e.g., "pending_approval", "approved", "rejected", "processed", "canceled"
    )
    required_permission: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="writing:billing",
    )

    # Human reviewer / approver audit fields
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=utc_now,
    )

    __table_args__ = (
        Index("ix_refund_requests_tenant_customer", "tenant_id", "customer_id"),
        Index("ix_refund_requests_tenant_status", "tenant_id", "status"),
        Index("ix_refund_requests_invoice_id", "invoice_id"),
    )
    tenant: Mapped["Tenant"] = relationship("Tenant", lazy="raise")
    customer: Mapped["Customer"] = relationship("Customer", lazy="raise")
    invoice: Mapped["Invoice | None"] = relationship("Invoice", lazy="raise")
    order: Mapped["Order | None"] = relationship("Order", lazy="raise")