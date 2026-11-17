from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException, status
from uuid import UUID
from typing import Optional

from src.nexacx.db.models.tenant import Tenant
from src.nexacx.db.models.customer import Customer
from src.nexacx.db.models.otp import ChatOTPVerification

async def get_tenant_by_widget_key(widget_key: str, db: AsyncSession) -> Tenant:
    result = await db.execute(select(Tenant).where(Tenant.widget_key == widget_key))
    tenant = result.scalars().first()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid widget configuration."
        )
    return tenant

async def get_customer_by_email_and_tenant(email: str, tenant_id: UUID, db: AsyncSession) -> Optional[Customer]:
    """Finds a customer strictly within the tenant's boundary."""
    result = await db.execute(
        select(Customer)
        .where(Customer.email == email)
        .where(Customer.tenant_id == tenant_id)
    )
    return result.scalars().first()

async def get_latest_valid_otp(customer_id: UUID, db: AsyncSession) -> Optional[ChatOTPVerification]:
    """Fetches the most recent unused OTP generated for this customer."""
    result = await db.execute(
        select(ChatOTPVerification)
        .where(ChatOTPVerification.customer_id == customer_id)
        .where(ChatOTPVerification.is_used == False)
        .order_by(ChatOTPVerification.created_at.desc())
    )
    return result.scalars().first()