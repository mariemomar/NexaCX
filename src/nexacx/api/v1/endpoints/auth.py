from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from src.nexacx.db.session import get_db
from src.nexacx.security.password import get_password_hash , verify_password
from src.nexacx.schemas import UserRegister, UserLogin , TokenResponse , UserResponse , AcceptInvitationRequest
from sqlalchemy import select
from src.nexacx.db.models.role import Role
from src.nexacx.db.models import User , Tenant , Role , Invitation
import uuid
from src.nexacx.security.jwt import create_access_token , create_refresh_token , verify_token
from sqlalchemy.orm import selectinload  
from src.nexacx.schemas.auth import RefreshTokenRequest
from src.nexacx.security.password import get_password_hash
from fastapi.security import OAuth2PasswordBearer
from datetime import timezone , datetime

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

    role_result = await db.execute(select(Role).where(Role.name == "Manager"))
    manager_role = role_result.scalars().first()
    
    if not manager_role:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default system role not found. Run database seeders."
        )

    hashed_password = get_password_hash(user_register.password)
    new_user = User(
        id=uuid.uuid4(),
        email=user_register.email,
        hashed_password=hashed_password,
        tenant_id=new_tenant.id,
        roles = [manager_role]
    )
    db.add(new_user)

    await db.commit()
    await db.refresh(new_user)

    result = await db.execute(
    select(User)
    .options(
            selectinload(User.tenant),
            selectinload(User.roles)
        )
        .where(User.id == new_user.id)
    )
    fully_loaded_user = result.scalars().first()

    return {
        "message": "User registered successfully.",
        "user_id": str(fully_loaded_user.id),
        "tenant": fully_loaded_user.tenant,
        "role" : [role.name for role in fully_loaded_user.roles]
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
        "sub": str(user.id),
        "tenant_id": str(user.tenant_id),
        "email": user.email,
        "roles": [role.name for role in user.roles] if hasattr(user, "roles") else []
    }


    access_token = create_access_token(data=token_payload)
    refresh_token = create_refresh_token(data=token_payload)
    # verify the token to ensure it's valid
    verify_token(access_token  , expected_type="access")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer"
    )

@auth_router.post("/refresh", response_model=TokenResponse)
async def refresh_token(refresh_request: RefreshTokenRequest , db: AsyncSession = Depends(get_db)):

    payload = verify_token(refresh_request.refresh_token , expected_type="refresh")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )
    result = await db.execute(
        select(User).options(
            selectinload(User.tenant), 
            selectinload(User.roles)
        ).where(User.id == user_id) 
    )
    user = result.scalars().first()
    if not user or not user.tenant or user.tenant.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User or tenant is not active.",
        )
    # create a refresh token payload
    token_payload = {
        "sub": str(user.id),
        "email": user.email,
        "tenant_id": str(user.tenant_id),
        "roles": [role.name for role in user.roles] if hasattr(user, "roles") else []
    }
    new_access_token = create_access_token(data=token_payload)

    return TokenResponse(
    access_token=new_access_token,
    refresh_token=refresh_request.refresh_token,
    token_type="bearer"
    )

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db))-> User:

    payload = verify_token(token, "access")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token.",
        )
    result = await db.execute(
        select(User).options(
            selectinload(User.tenant),
            selectinload(User.roles).selectinload(Role.permissions),
        ).where(User.id == user_id)
    )   
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )
    return user

@auth_router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return UserResponse(
        email=current_user.email,
        tenant_name=current_user.tenant.name if current_user.tenant else None,
        widget_key=current_user.tenant.widget_key ,
        tenant_id=current_user.tenant.id 
    )


@auth_router.post("/accept-invite" , status_code=status.HTTP_201_CREATED)
async def accept_invitation(
    body: AcceptInvitationRequest , db:AsyncSession = Depends(get_db)
    ):
    # find invitation by token 
    result = await db.execute(select(Invitation).where(Invitation.token == body.token))
    invite = result.scalars().first()

    if not invite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail = "Invalid invitation token"
        )

    # verify if it is expired or used
    if invite.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail = "This invitation already has been used!"
        )

    if datetime.now(timezone.utc) > invite.expires_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail = "This invitation has expired!"
            )
    
    role_result = await db.execute(select(Role).where(Role.id == invite.role_id))
    role = role_result.scalars().first()

    # 4. Create the new user and tie them directly to the manager's tenant_id!
    hashed_pwd = get_password_hash(body.password)  
    new_user = User(
        email=invite.email,
        hashed_password=hashed_pwd,
        tenant_id=invite.tenant_id,  # Inherits the exact tenant workspace
        roles=[role] if role else []
    )

    db.add(new_user)

    # 5. Mark invitation as used so it can't be reused
    invite.is_used = True

    await db.commit()
    await db.refresh(new_user)

    return {
        "message": "Account created successfully. You can now log in.",
        "email": new_user.email,
        "tenant_id": str(new_user.tenant_id)
    }