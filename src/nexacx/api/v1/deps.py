from fastapi import Depends, HTTPException, status
from src.nexacx.db.models import User
from src.nexacx.api.v1.endpoints.auth import get_current_user  # or wherever your existing auth dependency lives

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