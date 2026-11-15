from fastapi import APIRouter , status , Depends , HTTPException
from src.nexacx.schemas import RefundResponse , RefundCreate
from src.nexacx.db.models import User, PaymentTransaction , Invoice , Refund
from src.nexacx.db.session import get_db 
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.api.v1.deps import require_permission

from sqlalchemy import func
from sqlalchemy.future import select
import uuid


refund_router = APIRouter(prefix="/refund" , tags=["Refund Management"])

@refund_router.post("/" , response_model=RefundResponse ,status_code=status.HTTP_201_CREATED)
async def create_refund(
    body:RefundCreate,
    current_user : User = Depends(require_permission("billing:write")),
    db:AsyncSession = Depends(get_db)
):
    txn_result = await db.execute(
        select(PaymentTransaction)
        .where(body.payment_transaction_id == PaymentTransaction.id)
        .where(current_user.tenant_id == PaymentTransaction.tenant_id)
    )
    transaction = txn_result.scalars().first()
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment transaction not found in your workspace."
        )

    # verify transaction status is succeeded
    if transaction.status != "succeeded":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot refund a transaction with status '{transaction.status}'."
        )

    # get the invoice 

    # 3. Fetch the associated invoice
    invoice_result = await db.execute(
        select(Invoice)
        .where(Invoice.id == transaction.invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = invoice_result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated invoice not found."
        )
    # 4. Eligibility Rule: Check total already refunded against this transaction
    existing_refunds_result = await db.execute(
        select(func.sum(Refund.amount))
        .where(Refund.payment_transaction_id == transaction.id)
    )
    total_refunded_so_far = existing_refunds_result.scalar() or 0.0

    new_total_refunded = float(total_refunded_so_far) + body.amount
    if new_total_refunded > float(transaction.amount):
        max_allowed = float(transaction.amount) - float(total_refunded_so_far)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Refund amount exceeds available balance. Maximum refundable amount is {max_allowed:.2f}."
        )

    gateway_ref = f"sim_ref_{uuid.uuid4().hex[:10]}"
    remaining_balance = float(transaction.amount) - new_total_refunded
    refund = Refund(
        tenant_id=current_user.tenant_id,
        invoice_id=invoice.id,
        payment_transaction_id=transaction.id,
        amount=body.amount,
        currency=transaction.currency,
        reason=body.reason,
        status="succeeded",
        gateway_refund_reference=gateway_ref
    )
    db.add(refund)
    # 7. Update Invoice Status based on whether refund is full or partial
    if new_total_refunded >= float(invoice.total_amount):
        invoice.status = "refunded"
    else:
        invoice.status = "partially_refunded"

    await db.commit()
    await db.refresh(refund)

    return {
        "id": refund.id,
        "tenant_id": refund.tenant_id,
        "invoice_id": refund.invoice_id,
        "payment_transaction_id": refund.payment_transaction_id,
        "amount": refund.amount,
        "currency": refund.currency,
        "reason": refund.reason,
        "status": refund.status,
        "gateway_refund_reference": refund.gateway_refund_reference,
        "remaining_refundable_amount": round(remaining_balance, 2),
        "created_at": refund.created_at
    }

