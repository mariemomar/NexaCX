from uuid import UUID
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from src.nexacx.db.models import Invoice


class GetInvoiceInput(BaseModel):
    invoice_id : Optional[UUID] = None


async def execute_get_invoice(
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID,
    invoice_id: str | None = None,
) -> dict:
    invoice_scope = [
        Invoice.tenant_id == tenant_id,
        Invoice.customer_id == customer_id,
    ]

    # 1. Lookup by specific invoice_id
    if invoice_id:
        try:
            parsed_invoice_id = UUID(invoice_id)
        except ValueError:
            return {
                "status": "error",
                "message": "Invalid invoice_id format; expected a valid UUID.",
            }

        stmt = select(Invoice).where(*invoice_scope, Invoice.id == parsed_invoice_id)
        invoice = (await db.execute(stmt)).scalar_one_or_none()

        if not invoice:
            return {
                "status": "not_found",
                "message": "No matching invoice found for this customer.",
            }

    # 2. Fallback: customer's most recent invoice
    else:
        stmt = (
            select(Invoice)
            .where(*invoice_scope)
            .order_by(Invoice.created_at.desc(), Invoice.id.desc())
            .limit(1)
        )
        invoice = (await db.execute(stmt)).scalar_one_or_none()

        if not invoice:
            return {
                "status": "not_found",
                "message": "No invoices found for this customer.",
            }

    return {
        "status": "ok",
        "invoice": {
            "invoice_id": str(getattr(invoice, "id", None)),
            "invoice_status": getattr(invoice, "status", None),
            "total_amount": float(invoice.amount) if getattr(invoice, "amount", None) is not None else None,
            "due_date": invoice.due_date.isoformat() if getattr(invoice, "due_date", None) else None,
        },
    }