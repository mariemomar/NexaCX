import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from src.nexacx.api.v1.deps import require_permission
from src.nexacx.db.models import Invoice, PaymentTransaction, User
from src.nexacx.resilience.circuit_breaker import (
    AsyncCircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
)
from src.nexacx.schemas.payment import PaymentProcessRequest, PaymentTransactionResponse
from src.nexacx.db.session import get_db

payment_router = APIRouter(prefix="/payments", tags=["Payment Simulator"])

# Shared across requests in this process so failure counts persist across calls
payment_gateway_breaker = AsyncCircuitBreaker(
    name="payment_gateway_simulator",
    config=CircuitBreakerConfig(
        failure_threshold=5,
        recovery_timeout_seconds=30.0,
        half_open_max_calls=1,
    ),
)


@payment_router.get("/", status_code=status.HTTP_200_OK)
async def list_payments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PaymentTransaction)
        .where(PaymentTransaction.tenant_id == current_user.tenant_id)
        .order_by(PaymentTransaction.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    rows = result.scalars().all()
    total = await db.scalar(
        select(func.count()).select_from(PaymentTransaction)
        .where(PaymentTransaction.tenant_id == current_user.tenant_id)
    )
    return {"total": total or 0, "skip": skip, "limit": limit, "data": rows}


class _SimulatedGatewayError(RuntimeError):
    """Represents a transient/downstream payment gateway failure."""


async def _call_payment_gateway(outcome: str) -> str:
    """Simulated external payment call; trips the breaker when outcome == 'failed'."""
    if outcome == "failed":
        raise _SimulatedGatewayError("Payment gateway declined or timed out.")
    return f"sim_txn_{uuid.uuid4().hex[:10]}"


@payment_router.post(
    "/simulate",
    response_model=PaymentTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def simulate_payment(
    body: PaymentProcessRequest,
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    outcome = body.simulate_outcome.lower()
    if outcome not in {"succeeded", "failed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="simulate_outcome must be either 'succeeded' or 'failed'.",
        )

    # 1. Verify the invoice exists within the user's workspace (outside circuit breaker)
    invoice_result = await db.execute(
        select(Invoice)
        .where(Invoice.id == body.invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = invoice_result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found in your workspace.",
        )

    if invoice.status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invoice has already been paid.",
        )

    # 2. Call the simulated payment gateway through the circuit breaker
    try:
        gateway_ref = await payment_gateway_breaker.call(
            lambda: _call_payment_gateway(outcome)
        )
    except CircuitBreakerOpenError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Payment gateway circuit is open; retry after {exc.retry_after_seconds}s.",
            headers={"Retry-After": str(int(exc.retry_after_seconds) + 1)},
        ) from exc
    except _SimulatedGatewayError:
        # Optional: persist a "failed" PaymentTransaction row if you want failed attempts recorded
        failed_tx = PaymentTransaction(
            tenant_id=current_user.tenant_id,
            invoice_id=invoice.id,
            amount=body.amount,
            currency="USD",
            status="failed",
            gateway_reference=f"sim_fail_{uuid.uuid4().hex[:10]}",
        )
        db.add(failed_tx)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Payment gateway reported a failure.",
        )

    # 3. Gateway succeeded: record transaction and mark invoice paid
    transaction = PaymentTransaction(
        tenant_id=current_user.tenant_id,
        invoice_id=invoice.id,
        amount=body.amount,
        currency="USD",
        status="succeeded",
        gateway_reference=gateway_ref,
    )
    db.add(transaction)
    invoice.status = "paid"

    await db.commit()
    await db.refresh(transaction)

    return transaction
