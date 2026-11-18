from fastapi import APIRouter, Depends, Query, status , HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Customer
from src.nexacx.api.v1.deps import require_permission
from src.nexacx.schemas import CustomerCreate , CustomerResponse , CustomerUpdate
import uuid
from typing import Optional
from sqlalchemy import or_

customers_router = APIRouter(prefix="/customers", tags=["Customer Management"])

@customers_router.get("/", status_code=status.HTTP_200_OK)
async def list_customers(
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of records to return (max 100)"),
    current_user: User = Depends(require_permission("customers:read")),
    search: Optional[str] = Query(None, description="Search by name or email"),
    db: AsyncSession = Depends(get_db)
):

    query = select(Customer).where(Customer.tenant_id == current_user.tenant_id)

    # Apply search filter if provided by frontend search bar
    if search:
        search_pattern = f"%{search}%"
        query = query.where(
            or_(
                Customer.name.ilike(search_pattern),
                Customer.email.ilike(search_pattern)
            )
        )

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

@customers_router.post("/" , response_model = CustomerResponse , status_code= status.HTTP_201_CREATED)
async def create_customer(
    body: CustomerCreate,
    current_user:User = Depends(require_permission("customers:write")),
    db : AsyncSession = Depends(get_db)
):
    # check if customer already exist
    existing_check = await db.execute(
        select(Customer)
        .where(Customer.tenant_id == current_user.tenant_id)
        .where(Customer.email == body.email)
    )
    if existing_check.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A customer with this email already exists in your workspace."
        )

    # 2. Create new customer profile bound to the user's tenant
    new_customer = Customer(
        tenant_id=current_user.tenant_id,
        name=body.name,
        email=body.email,
        phone=body.phone,
        company=current_user.tenant.name
    )
    
    db.add(new_customer)
    await db.commit()
    await db.refresh(new_customer)

    return new_customer

@customers_router.patch("/{customer_id}", response_model=CustomerResponse, status_code=status.HTTP_200_OK)
async def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdate,
    current_user: User = Depends(require_permission("customers:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Fetch customer ensuring it belongs strictly to the user's tenant
    result = await db.execute(
        select(Customer)
        .where(Customer.id == customer_id)
        .where(Customer.tenant_id == current_user.tenant_id)
    )
    customer = result.scalars().first()
    
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your workspace."
        )

    # 2. If email is being updated, check for conflicts within the tenant
    if body.email and body.email != customer.email:
        email_check = await db.execute(
            select(Customer)
            .where(Customer.tenant_id == current_user.tenant_id)
            .where(Customer.email == body.email)
        )
        if email_check.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Another customer with this email already exists in your workspace."
            )

    # 3. Apply updates dynamically only for provided fields
    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(customer, key, value)

    await db.commit()
    await db.refresh(customer)
    return customer


@customers_router.delete("/{customer_id}", status_code=status.HTTP_200_OK)
async def delete_customer(
    customer_id: uuid.UUID,
    current_user: User = Depends(require_permission("customers:write")),
    db: AsyncSession = Depends(get_db)
):
    # 1. Fetch customer ensuring tenant isolation
    result = await db.execute(
        select(Customer)
        .where(Customer.id == customer_id)
        .where(Customer.tenant_id == current_user.tenant_id)
    )
    customer = result.scalars().first()
    
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your workspace."
        )

    # 2. Delete the customer record
    await db.delete(customer)
    await db.commit()
    
    return {"message": "Customer deleted successfully", "customer_id": str(customer_id)}