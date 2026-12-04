from fastapi import Depends, HTTPException, status, FastAPI, Request
import os
from contextlib import asynccontextmanager
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select


from src.nexacx.db.session import get_db
from src.nexacx.db.models import User, Role 
import uuid
from src.nexacx.security.jwt import  verify_token
from sqlalchemy.orm import selectinload 
from src.nexacx.db.models import User
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore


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


def require_permission(required_permission: str):
    """
    Dependency factory that checks if the authenticated user's roles 
    contain the specified permission string.
    """
    async def permission_dependency(current_user: User = Depends(get_current_user)) -> User:
        # Flatten all permissions across all roles assigned to the user
        user_permissions = {
            perm.name 
            for role in current_user.roles 
            for perm in role.permissions
        }
        
        if required_permission not in user_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {required_permission}"
            )
        return current_user
        
    return permission_dependency




def get_qdrant_store(request: Request) -> QdrantKnowledgeStore:
    store: QdrantKnowledgeStore | None = getattr(request.app.state, "qdrant_store", None)
    if store is None:
        raise RuntimeError("QdrantKnowledgeStore is not initialized on app.state.")
    return store