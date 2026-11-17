from uuid import UUID
from pydantic import BaseModel
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
 

from src.nexacx.db.models import Order

class GetOrderInput(BaseModel):
    order_id : UUID

async def get_order_tool(
        order_id : UUID,
        customer_id : UUID, 
        tenant_id : UUID,
        db:AsyncSession
)-> dict:
    result = await db.execute(
        select(Order)
        .where(Order.customer_id == customer_id)
        .where(Order.tenant_id == tenant_id)
        .where(Order.order_id == order_id)
        .limit(3)
    )

    order = result.scalars().first()
    if not order:
        return {
            "error" : "Order not found or you do not have permission to access this order."
        }    
    
    return {
        "order_id": str(order.id),
        "status": order.status,
        "total_amount": float(order.total_amount),
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {"item_name": item.name, "quantity": item.quantity, "price": float(item.price)}
            for item in order.items
        ] if hasattr(order, "items") else []
    }