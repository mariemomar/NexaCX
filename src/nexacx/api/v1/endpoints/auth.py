from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.db.session import get_db
from src.nexacx.security.password import get_password_hash , verify_password
from src.nexacx.schemas import UserRegister, UserLogin , TokenResponse
from sqlalchemy import select
from src.nexacx.db.models import User , Tenant
import uuid
from src.nexacx.security.jwt import create_access_token
from sqlalchemy.orm import selectinload  # 1. Import selectinload

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])

@auth_router.post("/register" , status_code = status.HTTP_201_CREATED)
async def register_user(user_register: UserRegister, db: AsyncSession = Depends(get_db)):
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


@auth_router.post("/login", response_model=TokenResponse)
async def login_user(user_login: UserLogin, db: AsyncSession = Depends(get_db)):

    result = await db.execute(
        select(User).options(
            selectinload(User.tenant), 
            selectinload(User.roles)
        ).where(User.email == user_login.email)
    )
    user = result.scalars().first()

    if not user or not verify_password(user_login.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.tenant.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is not active.",
        )
    
    # Generate JWT token

    token_payload = {
        "user_id": str(user.id),
        "tenant_id": str(user.tenant_id),
        "email": user.email,
        "roles": [role.name for role in user.roles] if hasattr(user, "roles") else []
    }

    access_token = create_access_token(data=token_payload)
    return TokenResponse(access_token=access_token, token_type="bearer")
    