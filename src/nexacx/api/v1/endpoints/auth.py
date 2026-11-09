from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.db.session import get_async_session
from src.nexacx.security.password import get_password_hash
from src.nexacx.schemas import UserRegister, UserLogin , TokenResponse
from sqlalchemy import select
from src.nexacx.db.models import User , Tenant
import uuid

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])

@auth_router.post("/register" , status_code = status.HTTP_201_CREATED)
async def register_user(user_register: UserRegister, db: AsyncSession = Depends(get_async_session)):
    # Check if the user already exists using email or the tenant name
    existing_user = await db.execute(
        select(User).where(User.email == user_register.email)
    )
    if existing_user.first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists.",
        ) 

    existent_tenant = await db.execute(
        select(Tenant).where(Tenant.name == user_register.tenant_name)
    )
    if existent_tenant.first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant with this name already exists.",
        )

    # 2. Automatically create a new Tenant (Company Workspace) using the name from the form
    new_tenant = Tenant(
        id=uuid.uuid4(),
        name=user_register.tenant_name,
        status="active"
    )
    db.add(new_tenant)
    await db.flush()

    hashed_password = get_password_hash(user_register.password)
    new_user = User(
        id=uuid.uuid4(),
        email=user_register.email,
        hashed_password=hashed_password,
        tenant_id=new_tenant.id
    )
    db.add(new_user)

    await db.commit()
    await db.refresh(new_user)

    return {
        "message": "User registered successfully.",
        "user_id": str(new_user.id),
        "tenant": new_tenant.name,
    }
