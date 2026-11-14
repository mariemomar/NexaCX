from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import uuid
from fastapi import Query
from sqlalchemy import func

from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Invoice , PaymentTransaction
from src.nexacx.schemas.payment import PaymentProcessRequest, PaymentTransactionResponse
from src.nexacx.api.v1.deps import require_permission

payment_router = APIRouter(prefix="/payments", tags=["Payment Simulator"])

@payment_router.post("/simulate", response_model=PaymentTransactionResponse, status_code=status.HTTP_201_CREATED)
async def simulate_payment(
    body: PaymentProcessRequest,
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Verify the invoice exists within the user's workspace
    invoice_result = await db.execute(
        select(Invoice)
        .where(Invoice.id == body.invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = invoice_result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found in your workspace."
        )

    if invoice.status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invoice has already been paid."
        )

    # 2. Simulate gateway behavior based on user request ("succeeded" or "failed")
    outcome = body.simulate_outcome.lower()
    if outcome not in ["succeeded", "failed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="simulate_outcome must be either 'succeeded' or 'failed'."
        )

    gateway_ref = f"sim_txn_{uuid.uuid4().hex[:10]}"

    # 3. Create the payment transaction record
    transaction = PaymentTransaction(
        tenant_id=current_user.tenant_id,
        invoice_id=invoice.id,
        amount=body.amount,
        currency="USD",
        status=outcome,
        gateway_reference=gateway_ref
    )
    db.add(transaction)

    # 4. If payment succeeded, update the invoice status automatically
    if outcome == "succeeded":
        invoice.status = "paid"

    await db.commit()
    await db.refresh(transaction)

    return transaction

@payment_router.get("/", status_code=status.HTTP_200_OK)
async def list_payments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db)
):
    """List all payment transactions across the workspace with pagination."""
    query = select(PaymentTransaction).where(PaymentTransaction.tenant_id == current_user.tenant_id)
    
    # Total count calculation
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total_count = total_result.scalar() or 0

    result = await db.execute(
        query.offset(skip).limit(limit).order_by(PaymentTransaction.created_at.desc())
    )
    transactions = result.scalars().all()

    return {
        "total": total_count,
        "skip": skip,
        "limit": limit,
        "data": transactions
    }


@payment_router.get("/invoice/{invoice_id}", status_code=status.HTTP_200_OK)
async def list_payments_by_invoice(
    invoice_id: uuid.UUID,
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db)
):
    """Fetch all payment attempts and transactions tied to a specific invoice."""
    # 1. Verify invoice belongs to the workspace
    invoice_check = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    if not invoice_check.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found in your workspace."
        )

    # 2. Fetch all payment transactions for this invoice
    result = await db.execute(
        select(PaymentTransaction)
        .where(PaymentTransaction.invoice_id == invoice_id)
        .where(PaymentTransaction.tenant_id == current_user.tenant_id)
        .order_by(PaymentTransaction.created_at.desc())
    )
    transactions = result.scalars().all()

    return {
        "invoice_id": str(invoice_id),
        "total_transactions": len(transactions),
        "data": transactions
    }