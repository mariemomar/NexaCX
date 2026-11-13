from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Customer
from src.nexacx.api.v1.deps import require_permission

customers_router = APIRouter(prefix="/customers", tags=["Customer Management"])

@customers_router.get("/", status_code=status.HTTP_200_OK)
async def list_customers(
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of records to return (max 100)"),
    current_user: User = Depends(require_permission("customers:read")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Optional: Get total count for the tenant (useful for frontend pagination controls)
    count_query = select(func.count()).select_from(Customer).where(Customer.tenant_id == current_user.tenant_id)
    total_result = await db.execute(count_query)
    total_count = total_result.scalar() or 0

    # 2. Fetch paginated records scoped strictly to the user's tenant
    result = await db.execute(
        select(Customer)
        .where(Customer.tenant_id == current_user.tenant_id)
        .offset(skip)
        .limit(limit)
    )
    customers = result.scalars().all()

    # 3. Return structured response with metadata
    return {
        "total": total_count,
        "skip": skip,
        "limit": limit,
        "data": customers
    }