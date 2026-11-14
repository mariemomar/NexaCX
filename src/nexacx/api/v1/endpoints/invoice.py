from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
import uuid

from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Customer, Invoice

from src.nexacx.schemas.invoice import InvoiceCreate, InvoiceResponse
from src.nexacx.api.v1.deps import require_permission

invoice_router = APIRouter(prefix="/invoices", tags=["Billing & Invoices"])

@invoice_router.get("/", status_code=status.HTTP_200_OK)
async def list_invoices(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db)
):
    query = select(Invoice).where(Invoice.tenant_id == current_user.tenant_id)
    
    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total_count = total_result.scalar() or 0

    result = await db.execute(query.offset(skip).limit(limit))
    invoices = result.scalars().all()

    return {
        "total": total_count,
        "skip": skip,
        "limit": limit,
        "data": invoices
    }


@invoice_router.post("/", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    body: InvoiceCreate,
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Verify customer exists in workspace
    customer_check = await db.execute(
        select(Customer)
        .where(Customer.id == body.customer_id)
        .where(Customer.tenant_id == current_user.tenant_id)
    )
    if not customer_check.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your workspace."
        )

    # 2. Check for duplicate invoice numbers within the tenant
    num_check = await db.execute(
        select(Invoice)
        .where(Invoice.tenant_id == current_user.tenant_id)
        .where(Invoice.invoice_number == body.invoice_number)
    )
    if num_check.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An invoice with this number already exists in your workspace."
        )

    new_invoice = Invoice(
        tenant_id=current_user.tenant_id,
        customer_id=body.customer_id,
        order_id=body.order_id,
        invoice_number=body.invoice_number,
        status=body.status,
        total_amount=body.total_amount,
        due_date=body.due_date
    )

    db.add(new_invoice)
    await db.commit()
    await db.refresh(new_invoice)
    return new_invoice

@invoice_router.get("/customer/{customer_id}", status_code=status.HTTP_200_OK)
async def list_invoices_by_customer(
    customer_id: uuid.UUID,
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Verify that the customer exists and belongs to the user's workspace
    customer_check = await db.execute(
        select(Customer)
        .where(Customer.id == customer_id)
        .where(Customer.tenant_id == current_user.tenant_id)
    )
    if not customer_check.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your workspace."
        )

    # 2. Fetch all invoices belonging strictly to this customer
    result = await db.execute(
        select(Invoice)
        .where(Invoice.customer_id == customer_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
        .order_by(Invoice.created_at.desc())
    )
    invoices = result.scalars().all()

    return {
        "customer_id": str(customer_id),
        "total_invoices": len(invoices),
        "data": invoices
    }


@invoice_router.get("/number/{invoice_number}", response_model=InvoiceResponse, status_code=status.HTTP_200_OK)
async def get_invoice_by_number(
    invoice_number: str,
    current_user: User = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Invoice)
        .where(Invoice.invoice_number == invoice_number)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice '{invoice_number}' not found in your workspace."
        )

    return invoice

from src.nexacx.schemas.invoice import InvoiceUpdateStatus

@invoice_router.patch("/{invoice_id}/status", response_model=InvoiceResponse, status_code=status.HTTP_200_OK)
async def update_invoice_status(
    invoice_id: uuid.UUID,
    body: InvoiceUpdateStatus,
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Fetch the invoice with tenant isolation
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found in your workspace."
        )

    # 2. Validate allowed status options
    valid_statuses = ["draft", "issued", "paid", "void"]
    if body.status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        )

    # 3. Update status and commit
    invoice.status = body.status
    await db.commit()
    await db.refresh(invoice)

    return invoice

@invoice_router.delete("/{invoice_id}", status_code=status.HTTP_200_OK)
async def delete_invoice(
    invoice_id: uuid.UUID,
    current_user: User = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Fetch the invoice with tenant isolation
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .where(Invoice.tenant_id == current_user.tenant_id)
    )
    invoice = result.scalars().first()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found in your workspace."
        )

    # 2. Delete the invoice from the database
    await db.delete(invoice)
    await db.commit()

    return {
        "message": "Invoice successfully deleted.",
        "invoice_id": str(invoice_id)
    }