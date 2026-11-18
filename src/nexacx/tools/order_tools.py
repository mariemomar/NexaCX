from uuid import UUID
from typing import Optional

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select


from src.nexacx.db.models import Order


class GetOrderInput(BaseModel):
    order_id: Optional[UUID] = None


async def get_order_tool(
        order_id: Optional[UUID],
        customer_id: UUID,
        tenant_id: UUID,
        db: AsyncSession,
) -> dict:
    query = (
        select(Order)
        .where(Order.customer_id == customer_id)
        .where(Order.tenant_id == tenant_id)
    )

    if order_id is not None:
        query = query.where(Order.id == order_id).limit(1)
        result = await db.execute(query)
        order = result.scalars().first()
        if not order:
            return {
                "error": "Order not found or you do not have permission to access this order."
            }
        return _serialize_order(order)

    query = query.order_by(Order.created_at.desc().nullslast()).limit(3)
    result = await db.execute(query)
    orders = result.scalars().all()
    return {"orders": [_serialize_order(order) for order in orders]}


def _serialize_order(order: Order) -> dict:
    return {
        "order_id": str(order.id),
        "status": order.status,
        "total_amount": float(order.total_amount),
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {"item_name": item.name, "quantity": item.quantity, "price": float(item.price)}
            for item in order.items
        ] if hasattr(order, "items") else [],
    }