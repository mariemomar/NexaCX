from src.nexacx.schemas import RefundResponse , RefundCreate,RefundDecisionResponse, RefundDecisionRequest
from src.nexacx.db.models import User, PaymentTransaction , Invoice , Refund
from src.nexacx.db.session import get_db 
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.api.v1.deps import require_permission
from src.nexacx.db.models import RefundRequest

from fastapi import APIRouter , status , Depends , HTTPException, Query, Request, Header
from fastapi.encoders import jsonable_encoder
from typing import Optional
from uuid import UUID
from sqlalchemy import func, or_, and_, select
from sqlalchemy.future import select
import uuid
from uuid import UUID
from datetime import datetime, timezone
from src.nexacx.services.audit import record_audit, replay_idempotent, request_fingerprint, save_idempotency



refund_router = APIRouter(prefix="/refund" , tags=["Refund Management"])

@refund_router.post("/" , response_model=RefundResponse ,status_code=status.HTTP_201_CREATED)
async def create_refund(
    body:RefundCreate,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user : User = Depends(require_permission("billing:write")),
    db:AsyncSession = Depends(get_db)
):
    fingerprint = request_fingerprint(body.model_dump(mode="json"))
    replay = await replay_idempotent(db, tenant_id=current_user.tenant_id,
        operation="refund.create", key=idempotency_key, fingerprint=fingerprint)
    if replay:
        return replay[1]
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

    await db.flush()
    response_body = {
        "id": refund.id, "tenant_id": refund.tenant_id, "invoice_id": refund.invoice_id,
        "payment_transaction_id": refund.payment_transaction_id, "amount": refund.amount,
        "currency": refund.currency, "reason": refund.reason, "status": refund.status,
        "gateway_refund_reference": refund.gateway_refund_reference,
        "remaining_refundable_amount": round(remaining_balance, 2), "created_at": refund.created_at,
    }
    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="refund.created", resource_type="refund", resource_id=refund.id,
        details={"amount": str(body.amount), "currency": transaction.currency, "invoice_id": str(invoice.id)}, request=request)
    save_idempotency(db, tenant_id=current_user.tenant_id, operation="refund.create",
        key=idempotency_key, fingerprint=fingerprint, status_code=201,
        body=jsonable_encoder(response_body))
    await db.commit()
    await db.refresh(refund)

    return response_body






@refund_router.get("/", status_code=status.HTTP_200_OK)
async def list_refund_requests(
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of records to return (max 100)"),
    current_user: User = Depends(require_permission("billing:read")),
    search: Optional[str] = Query(None, description="Search by name or email"),
    db: AsyncSession = Depends(get_db)
):

    query = select(RefundRequest).where(RefundRequest.tenant_id == current_user.tenant_id)

    # Apply search filter if provided by frontend search bar
    if search:
        search_pattern = f"%{search}%"
        query = query.where(
            or_(
                RefundRequest.name.ilike(search_pattern),
                RefundRequest.email.ilike(search_pattern)
            )
        )

    # 1. Optional: Get total count for the tenant (useful for frontend pagination controls)
    count_query = select(func.count()).select_from(RefundRequest).where(RefundRequest.tenant_id == current_user.tenant_id)
    total_result = await db.execute(count_query)
    total_count = total_result.scalar() or 0

    # 2. Fetch paginated records scoped strictly to the user's tenant
    result = await db.execute(
        select(RefundRequest)
        .where(RefundRequest.tenant_id == current_user.tenant_id)
        .offset(skip)
        .limit(limit)
    )
    RefundRequests = result.scalars().all()

    # 3. Return structured response with metadata
    return {
        "total": total_count,
        "skip": skip,
        "limit": limit,
        "data": RefundRequests
    }





# async def _transition_refund_status(
#     *,
#     db: AsyncSession,
#     refund_id: UUID,
#     tenant_id: UUID,
#     target_status: str,
#     decision: RefundDecisionRequest,
# ) -> RefundRequest:
#     # Scope strictly by both refund_id and tenant_id
#     stmt = select(RefundRequest).where(
#         and_(
#             RefundRequest.id == refund_id,
#             RefundRequest.tenant_id == tenant_id,
#         )
#     )
#     refund = (await db.execute(stmt)).scalar_one_or_none()

#     if refund is None:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Refund request not found for this tenant.",
#         )

#     if refund.status != "pending_approval":
#         raise HTTPException(
#             status_code=status.HTTP_409_CONFLICT,
#             detail=f"Cannot transition refund from '{refund.status}' to '{target_status}'.",
#         )

#     refund.status = target_status
#     if hasattr(refund, "updated_at"):
#         refund.updated_at = datetime.now(timezone.utc)
#     if decision.reviewer_id and hasattr(refund, "reviewed_by"):
#         refund.reviewed_by = decision.reviewer_id
#     if decision.note and hasattr(refund, "review_note"):
#         refund.review_note = decision.note

#     await db.commit()
#     await db.refresh(refund)
#     return refund

async def update_refund_status_in_db(
    *,
    db: AsyncSession,
    refund_id: UUID,
    tenant_id: UUID,
    new_status: str,
    reviewer_id: UUID | None = None,
    review_note: str | None = None,
    actor_id: UUID | None = None,
    request: Request | None = None,
) -> RefundRequest:
    if new_status not in {"approved", "rejected"}:
        raise ValueError(f"Unsupported target status: {new_status}")

    stmt = select(RefundRequest).where(
        and_(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = (await db.execute(stmt)).scalar_one_or_none()

    if refund is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found for this tenant.",
        )

    if refund.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot change refund status from '{refund.status}' to '{new_status}'.",
        )

    refund.status = new_status

    if hasattr(refund, "updated_at"):
        refund.updated_at = datetime.now(timezone.utc)
    if new_status == "approved" and hasattr(refund, "approved_at"):
        refund.approved_at = datetime.now(timezone.utc)
    if new_status == "rejected" and hasattr(refund, "rejected_at"):
        refund.rejected_at = datetime.now(timezone.utc)
    if reviewer_id is not None and hasattr(refund, "reviewed_by"):
        refund.reviewed_by = reviewer_id
    if review_note is not None and hasattr(refund, "review_note"):
        refund.review_note = review_note

    record_audit(db, tenant_id=tenant_id, actor_id=actor_id,
        action=f"refund.{new_status}", resource_type="refund_request", resource_id=refund.id,
        details={"from_status": "pending_approval", "to_status": new_status,
                 "review_note": review_note}, request=request)
    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist refund status update.",
        ) from exc

    await db.refresh(refund)
    return refund

@refund_router.post(
    "/approve",
    response_model=RefundDecisionResponse,
    status_code=status.HTTP_200_OK,    
)
async def approve_refund_request(
    payload: RefundDecisionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("billing:write")),
):
    fingerprint = request_fingerprint(payload.model_dump(mode="json"))
    replay = await replay_idempotent(db, tenant_id=current_user.tenant_id,
        operation="refund.approve", key=idempotency_key, fingerprint=fingerprint)
    if replay:
        return replay[1]
    refund = await update_refund_status_in_db(
        db=db,
        refund_id=payload.refund_request_id,
        tenant_id=current_user.tenant_id,
        new_status="approved",
        reviewer_id=getattr(payload, "reviewer_id", None) or current_user.id,
        review_note=getattr(payload, "note", None),
        actor_id=current_user.id, request=request,
    )
    # Trigger external payment/refund gateway call here if your billing flow requires it
    response = RefundDecisionResponse.model_validate(refund)
    save_idempotency(db, tenant_id=current_user.tenant_id, operation="refund.approve",
        key=idempotency_key, fingerprint=fingerprint, status_code=200,
        body=jsonable_encoder(response.model_dump(mode="json")))
    await db.commit()
    return response


@refund_router.post(
    "/reject",
    response_model=RefundDecisionResponse,
    status_code=status.HTTP_200_OK,
)
async def reject_refund_request(

    payload: RefundDecisionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    fingerprint = request_fingerprint(payload.model_dump(mode="json"))
    replay = await replay_idempotent(db, tenant_id=current_user.tenant_id,
        operation="refund.reject", key=idempotency_key, fingerprint=fingerprint)
    if replay:
        return replay[1]
    refund = await update_refund_status_in_db(
        db=db,
        refund_id=payload.refund_request_id,
        tenant_id=current_user.tenant_id,
        new_status="rejected",
        reviewer_id=getattr(payload, "reviewer_id", None) or current_user.id,
        review_note=getattr(payload, "note", None),
        actor_id=current_user.id, request=request,
    )
    response = RefundDecisionResponse.model_validate(refund)
    save_idempotency(db, tenant_id=current_user.tenant_id, operation="refund.reject",
        key=idempotency_key, fingerprint=fingerprint, status_code=200,
        body=jsonable_encoder(response.model_dump(mode="json")))
    await db.commit()
    return response
