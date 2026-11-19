from typing import Optional
from uuid import UUID
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models import Invoice , PaymentTransaction

class GetPaymentInput(BaseModel):
    payment_id: Optional[UUID] = None
    invoice_id: Optional[UUID] = None

async def execute_check_payment_status(
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID,
    invoice_id: str | None = None,
    payment_id: str | None = None,
) -> dict:
    invoice_scope = [
        Invoice.tenant_id == tenant_id,
        Invoice.customer_id == customer_id,
    ]

    # 1. Direct lookup by payment_id (verified via parent Invoice ownership)
    if payment_id:
        try:
            parsed_payment_id = UUID(payment_id)
        except ValueError:
            return {"status": "error", "message": "Invalid payment_id format; expected a valid UUID."}

        stmt = (
            select(PaymentTransaction, Invoice)
            .join(Invoice, PaymentTransaction.invoice_id == Invoice.id)
            .where(*invoice_scope, PaymentTransaction.id == parsed_payment_id)
        )
        row = (await db.execute(stmt)).first()

    # 2. Lookup by invoice_id (verified for this customer & tenant)
    elif invoice_id:
        try:
            parsed_invoice_id = UUID(invoice_id)
        except ValueError:
            return {"status": "error", "message": "Invalid invoice_id format; expected a valid UUID."}

        invoice_stmt = select(Invoice).where(*invoice_scope, Invoice.id == parsed_invoice_id)
        invoice = (await db.execute(invoice_stmt)).scalar_one_or_none()
        if not invoice:
            return {"status": "not_found", "message": "No matching invoice found for this customer."}

        stmt = (
            select(PaymentTransaction, Invoice)
            .join(Invoice, PaymentTransaction.invoice_id == Invoice.id)
            .where(*invoice_scope, PaymentTransaction.invoice_id == parsed_invoice_id)
            .order_by(PaymentTransaction.created_at.desc(), PaymentTransaction.id.desc())
            .limit(1)
        )
        row = (await db.execute(stmt)).first()

        if not row:
            return {
                "status": "not_found",
                "message": "Invoice found, but no payment attempt has been recorded for it yet.",
                "invoice_id": str(invoice.id),
                "invoice_status": getattr(invoice, "status", None),
            }

    # 3. Fallback: latest payment across this customer's invoices
    else:
        latest_invoice_stmt = (
            select(Invoice)
            .where(*invoice_scope)
            .order_by(Invoice.created_at.desc(), Invoice.id.desc())
            .limit(1)
        )
        latest_invoice = (await db.execute(latest_invoice_stmt)).scalar_one_or_none()

        if not latest_invoice:
            return {
                "status": "not_found",
                "message": "No invoices or payments found for this customer.",
            }

        stmt = (
            select(PaymentTransaction, Invoice)
            .join(Invoice, PaymentTransaction.invoice_id == Invoice.id)
            .where(*invoice_scope, PaymentTransaction.invoice_id == latest_invoice.id)
            .order_by(PaymentTransaction.created_at.desc(), PaymentTransaction.id.desc())
            .limit(1)
        )
        row = (await db.execute(stmt)).first()

        if not row:
            return {
                "status": "unpaid",
                "message": "No payment attempt has been recorded yet for your latest invoice.",
                "invoice": {
                    "invoice_id": str(getattr(latest_invoice, "id", None)),
                    "invoice_status": getattr(latest_invoice, "status", None),
                    "amount": float(latest_invoice.total_amount) if getattr(latest_invoice, "total_amount", None) is not None else None,
                },
            }

    if not row:
        return {"status": "not_found", "message": "No payment record found for this customer."}

    payment, invoice = row

    return {
        "status": "ok",
        "payment": {
            "payment_id": str(payment.id),
            "invoice_id": str(invoice.id),
            "payment_status": payment.status,
            "amount": float(payment.amount),
            "currency": payment.currency,
        },
    }