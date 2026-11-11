from datetime import datetime, timedelta, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from src.nexacx.api.v1.endpoints.auth import get_current_user
from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Role , Invitation
from src.nexacx.schemas import InviteRequest , DeleteMemberRequest
from src.nexacx.api.v1.deps import require_permission

team_router = APIRouter(prefix="/team" , tags=["Team Management"])

@team_router.post("/invite" , status_code = status.HTTP_201_CREATED)
async def invite_team_member(
    body:InviteRequest,
    # current_user: User = Depends(require_permission("team:invite")),
    current_user: User = Depends(get_current_user),
    db : AsyncSession = Depends(get_db)
):
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    if not is_manager:
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail="Only managers can invite new team members"
        )

    # check if user with this email exists
    existing_user = await db.execute(select(User).where(
        User.email == body.email
    ))
    if existing_user.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists"
        )
    
    role_result = await db.execute(select(Role).where(Role.name == body.role_name))
    target_role = role_result.scalars().first()
    if not target_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role f{body.role_name} Not Found"
        )

    # create inivitation 

    expires = datetime.now(timezone.utc) + timedelta(hours=48)
    invitation = Invitation(
        email = body.email ,
        tenant_id = current_user.tenant_id,
        role_id = target_role.id,
        expires_at = expires,
        is_used = False

    )
    db.add(invitation)
    await db.commit()
    await db.refresh(invitation)
    return {
        "message": f"Invitation successfully sent to {body.email}",
        "invite_token": invitation.token  # Return for easy testing in Postman/Swagger
    }


@team_router.delete("/delete" ,  status_code = status.HTTP_200_OK)
async def remove_team_member(
    body:DeleteMemberRequest,
    current_user : User = Depends(require_permission("team:remove")),
    db:AsyncSession = Depends(get_db)):

    # check if it is a manager
    is_manager = any(
        role.name == "Manager"
        for role in current_user.roles
    )
    if not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail= "Only managers can remove team members"
        )

    result = await db.execute(
        select(User).options(
            selectinload(User.roles),
            selectinload(User.tenant),
        ).where(
            (User.email == body.email) & (current_user.tenant_id == User.tenant_id)
        )
    )
    target_user = result.scalars().first()
    if not target_user:
        raise HTTPException(
            status_code= status.HTTP_400_BAD_REQUEST,
            detail= "User with this email not found"
        )
    
    # 4. Prevent the manager from deleting themselves
    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove yourself from the workspace"
        )

    # 5. Delete the user from the database
    await db.delete(target_user)
    await db.commit()

    return {
        "message": f"Successfully removed {body.email} from the workspace.",
        "removed_user_id": str(target_user.id)
    }