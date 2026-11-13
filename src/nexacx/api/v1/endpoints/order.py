from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
import uuid
from typing import Optional

from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Customer, Order
from src.nexacx.schemas.order import OrderCreate, OrderUpdate, OrderResponse
from src.nexacx.api.v1.deps import require_permission

order_router = APIRouter(prefix="/orders", tags=["Order Management"])

@order_router.get("/", status_code=status.HTTP_200_OK)
async def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    customer_id: Optional[uuid.UUID] = Query(None, description="Filter orders by specific customer"),
    current_user: User = Depends(require_permission("orders:read")),
    db: AsyncSession = Depends(get_db)
):
    query = select(Order).where(Order.tenant_id == current_user.tenant_id)
    
    if customer_id:
        query = query.where(Order.customer_id == customer_id)

    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total_count = total_result.scalar() or 0

    # Paginated results
    result = await db.execute(query.offset(skip).limit(limit))
    orders = result.scalars().all()

    return {
        "total": total_count,
        "skip": skip,
        "limit": limit,
        "data": orders
    }


@order_router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    body: OrderCreate,
    current_user: User = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db)
):
    # Security check: Ensure the customer belongs to the user's tenant workspace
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

    new_order = Order(
        tenant_id=current_user.tenant_id,
        customer_id=body.customer_id,
        status=body.status,
        total_amount=body.total_amount,
        notes=body.notes
    )

    db.add(new_order)
    await db.commit()
    await db.refresh(new_order)
    return new_order


@order_router.patch("/{order_id}", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def update_order(
    order_id: uuid.UUID,
    body: OrderUpdate,
    current_user: User = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .where(Order.tenant_id == current_user.tenant_id)
    )
    order = result.scalars().first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found in your workspace."
        )

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(order, key, value)

    await db.commit()
    await db.refresh(order)
    return order


@order_router.delete("/{order_id}", status_code=status.HTTP_200_OK)
async def delete_order(
    order_id: uuid.UUID,
    current_user: User = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .where(Order.tenant_id == current_user.tenant_id)
    )
    order = result.scalars().first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found in your workspace."
        )

    await db.delete(order)
    await db.commit()
    return {"message": "Order deleted successfully", "order_id": str(order_id)}