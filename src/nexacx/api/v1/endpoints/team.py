from datetime import datetime, timedelta, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from src.nexacx.api.v1.deps import get_current_user
from src.nexacx.db.session import get_db
from src.nexacx.db.models import User , Role , Invitation
from src.nexacx.schemas import InviteRequest , DeleteMemberRequest
from src.nexacx.api.v1.deps import require_permission
from src.nexacx.services.audit import record_audit

team_router = APIRouter(prefix="/team" , tags=["Team Management"])

@team_router.get("/", status_code=status.HTTP_200_OK)
async def list_team_members(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not any(role.name == "Manager" for role in current_user.roles):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only managers can view workspace members.")
    result = await db.execute(
        select(User).options(selectinload(User.roles)).where(User.tenant_id == current_user.tenant_id)
    )
    members = result.scalars().all()
    return {"total": len(members), "data": [
        {"id": str(member.id), "email": member.email, "roles": [role.name for role in member.roles]}
        for member in members
    ]}

@team_router.post("/invite" , status_code = status.HTTP_201_CREATED)
async def invite_team_member(
    body:InviteRequest,
    request: Request,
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
    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="team.invitation_created", resource_type="invitation", resource_id=invitation.id,
        details={"email": body.email, "role": body.role_name}, request=request)
    await db.commit()
    await db.refresh(invitation)
    return {
        "message": f"Invitation successfully sent to {body.email}",
        "invite_token": invitation.token  # Return for easy testing in Postman/Swagger
    }


@team_router.delete("/delete" ,  status_code = status.HTTP_200_OK)
async def remove_team_member(
    body:DeleteMemberRequest,
    request: Request,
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
    removed_id = target_user.id
    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="team.member_removed", resource_type="user", resource_id=removed_id,
        details={"email": target_user.email}, request=request)
    await db.delete(target_user)
    await db.commit()

    return {
        "message": f"Successfully removed {body.email} from the workspace.",
        "removed_user_id": str(removed_id)
    }
