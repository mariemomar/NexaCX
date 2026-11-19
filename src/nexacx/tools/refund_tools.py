from uuid import UUID
from typing import Optional
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models import Invoice, Order, RefundRequest


class GetRefundInput(BaseModel):
    reason: str
    order_id: Optional[UUID] = None
    invoice_id: Optional[UUID] = None


PAID_STATUSES = {"paid", "settled", "completed"}


async def execute_request_refund(
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID,
    reason: str,
    order_id: str | None = None,
    invoice_id: str | None = None,
) -> dict:
    cleaned_reason = (reason or "").strip()
    if not cleaned_reason:
        return {
            "status": "needs_info",
            "message": "A reason is required before submitting a refund request.",
        }

    parsed_order_id: UUID | None = None
    if order_id:
        try:
            parsed_order_id = UUID(str(order_id))
        except ValueError:
            return {"status": "error", "message": "Invalid order_id format; expected a valid UUID."}

    parsed_invoice_id: UUID | None = None
    if invoice_id:
        try:
            parsed_invoice_id = UUID(str(invoice_id))
        except ValueError:
            return {"status": "error", "message": "Invalid invoice_id format; expected a valid UUID."}

    matched_order: Order | None = None
    matched_invoice: Invoice | None = None

    # 1. Verify ownership if order_id was provided
    if parsed_order_id:
        order_stmt = select(Order).where(
            Order.id == parsed_order_id,
            Order.tenant_id == tenant_id,
            Order.customer_id == customer_id,
        )
        matched_order = (await db.execute(order_stmt)).scalar_one_or_none()
        if not matched_order:
            return {"status": "not_found", "message": "No matching order found for this customer."}

        # If order links to an invoice and invoice_id wasn't explicitly passed, resolve it
        if not parsed_invoice_id and getattr(matched_order, "invoice_id", None):
            parsed_invoice_id = matched_order.invoice_id

    # 2. Verify ownership if invoice_id was provided (or resolved from order)
    if parsed_invoice_id:
        invoice_stmt = select(Invoice).where(
            Invoice.id == parsed_invoice_id,
            Invoice.tenant_id == tenant_id,
            Invoice.customer_id == customer_id,
        )
        matched_invoice = (await db.execute(invoice_stmt)).scalar_one_or_none()
        if not matched_invoice:
            return {"status": "not_found", "message": "No matching invoice found for this customer."}

    # 3. Fallback: if neither ID was provided, look up the customer's latest invoice & latest order
    if not parsed_order_id and not parsed_invoice_id:
        latest_invoice_stmt = (
            select(Invoice)
            .where(Invoice.tenant_id == tenant_id, Invoice.customer_id == customer_id)
            .order_by(Invoice.created_at.desc(), Invoice.id.desc())
            .limit(1)
        )
        matched_invoice = (await db.execute(latest_invoice_stmt)).scalar_one_or_none()
        if matched_invoice:
            parsed_invoice_id = matched_invoice.id

        latest_order_stmt = (
            select(Order)
            .where(Order.tenant_id == tenant_id, Order.customer_id == customer_id)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(1)
        )
        matched_order = (await db.execute(latest_order_stmt)).scalar_one_or_none()
        if matched_order:
            parsed_order_id = matched_order.id

        if not parsed_invoice_id and not parsed_order_id:
            return {
                "status": "not_found",
                "message": "No order or invoice found for this customer to attach a refund request to.",
            }

    # 4. Enforce paid status whenever an invoice is matched (explicit OR fallback)
    if matched_invoice:
        current_invoice_status = (getattr(matched_invoice, "status", "") or "").lower()
        if current_invoice_status not in PAID_STATUSES:
            return {
                "status": "ineligible",
                "reason_code": "invoice_not_paid",
                "invoice_id": str(matched_invoice.id),
                "invoice_status": matched_invoice.status,
                "message": (
                    f"Cannot submit a refund request because invoice {matched_invoice.id} "
                    f"has status '{matched_invoice.status}' rather than paid."
                ),
            }

    # 5. Prevent duplicate pending requests on the same invoice/order
    dup_filters = [
        RefundRequest.tenant_id == tenant_id,
        RefundRequest.customer_id == customer_id,
        RefundRequest.status == "pending_approval",
    ]
    if parsed_invoice_id:
        dup_filters.append(RefundRequest.invoice_id == parsed_invoice_id)
    elif parsed_order_id:
        dup_filters.append(RefundRequest.order_id == parsed_order_id)

    existing_req = (await db.execute(select(RefundRequest).where(*dup_filters).limit(1))).scalar_one_or_none()
    if existing_req:
        return {
            "status": "already_exists",
            "message": "A refund request for this item is already pending human approval.",
            "request_id": str(existing_req.id),
        }

    # 6. Create refund request awaiting human approval (`writing:billing`)
    refund_req = RefundRequest(
        tenant_id=tenant_id,
        customer_id=customer_id,
        order_id=parsed_order_id,
        invoice_id=parsed_invoice_id,
        amount=getattr(matched_invoice, "amount", None) if matched_invoice else None,
        currency=getattr(matched_invoice, "currency", None) if matched_invoice else None,
        reason=cleaned_reason,
        status="pending_approval",
        required_permission="writing:billing",
    )
    db.add(refund_req)
    await db.commit()
    await db.refresh(refund_req)

    return {
        "status": "pending_approval",
        "refund_request": {
            "request_id": str(refund_req.id),
            "status": refund_req.status,
            "order_id": str(refund_req.order_id) if refund_req.order_id else None,
            "invoice_id": str(refund_req.invoice_id) if refund_req.invoice_id else None,
            "amount": float(refund_req.amount) if refund_req.amount is not None else None,
            "currency": refund_req.currency,
            "reason": refund_req.reason,
            "message": (
                "Refund request submitted and queued for human approval "
                "(requires writing:billing permission to approve)."
            ),
        },
    }

class GetRefundStatusInput(BaseModel):
    refund_id: Optional[UUID] = None
    invoice_id: Optional[UUID] = None
    order_id: Optional[UUID] = None


def _parse_optional_uuid(value: str | UUID | None, field_name: str) -> tuple[UUID | None, str | None]:
    if value is None or value == "":
        return None, None
    if isinstance(value, UUID):
        return value, None
    try:
        return UUID(str(value)), None
    except ValueError:
        return None, f"Invalid {field_name} format; expected a valid UUID."


async def execute_get_refund_status(
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID,
    refund_id: str | None = None,
    invoice_id: str | None = None,
    order_id: str | None = None,
) -> dict:
    parsed_refund_id, err = _parse_optional_uuid(refund_id, "refund_id")
    if err:
        return {"status": "error", "message": err}

    parsed_invoice_id, err = _parse_optional_uuid(invoice_id, "invoice_id")
    if err:
        return {"status": "error", "message": err}

    parsed_order_id, err = _parse_optional_uuid(order_id, "order_id")
    if err:
        return {"status": "error", "message": err}

    base_scope = [
        RefundRequest.tenant_id == tenant_id,
        RefundRequest.customer_id == customer_id,
    ]

    # 1. Direct lookup by refund_id
    if parsed_refund_id:
        stmt = select(RefundRequest).where(*base_scope, RefundRequest.id == parsed_refund_id)
        refund_req = (await db.execute(stmt)).scalar_one_or_none()
        if not refund_req:
            return {
                "status": "not_found",
                "message": "No matching refund request found for this customer.",
            }

    # 2. Lookup by invoice_id (most recent refund request for that invoice)
    elif parsed_invoice_id:
        stmt = (
            select(RefundRequest)
            .where(*base_scope, RefundRequest.invoice_id == parsed_invoice_id)
            .order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc())
            .limit(1)
        )
        refund_req = (await db.execute(stmt)).scalar_one_or_none()
        if not refund_req:
            return {
                "status": "not_found",
                "message": "No refund request found for that invoice.",
                "invoice_id": str(parsed_invoice_id),
            }

    # 3. Lookup by order_id (most recent refund request for that order)
    elif parsed_order_id:
        stmt = (
            select(RefundRequest)
            .where(*base_scope, RefundRequest.order_id == parsed_order_id)
            .order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc())
            .limit(1)
        )
        refund_req = (await db.execute(stmt)).scalar_one_or_none()
        if not refund_req:
            return {
                "status": "not_found",
                "message": "No refund request found for that order.",
                "order_id": str(parsed_order_id),
            }

    # 4. Fallback: customer's most recent refund request
    else:
        stmt = (
            select(RefundRequest)
            .where(*base_scope)
            .order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc())
            .limit(1)
        )
        refund_req = (await db.execute(stmt)).scalar_one_or_none()
        if not refund_req:
            return {
                "status": "not_found",
                "message": "No refund requests found for this customer.",
            }

    return {
        "status": "ok",
        "refund_request": {
            "request_id": str(refund_req.id),
            "refund_status": refund_req.status,  # e.g., "pending_approval", "approved", "rejected", "processed"
            "order_id": str(refund_req.order_id) if refund_req.order_id else None,
            "invoice_id": str(refund_req.invoice_id) if refund_req.invoice_id else None,
            "amount": float(refund_req.amount) if refund_req.amount is not None else None,
            "currency": refund_req.currency,
            "reason": refund_req.reason,
            "reviewer_note": refund_req.reviewer_note,
            "reviewed_at": refund_req.reviewed_at.isoformat() if refund_req.reviewed_at else None,
            "created_at": refund_req.created_at.isoformat() if refund_req.created_at else None,
            "updated_at": refund_req.updated_at.isoformat() if refund_req.updated_at else None,
        },
    }