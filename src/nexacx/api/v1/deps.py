from fastapi import Depends, HTTPException, status, FastAPI, Request
import os
from contextlib import asynccontextmanager


from src.nexacx.db.models import User
from src.nexacx.api.v1.endpoints.auth import get_current_user  
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore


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