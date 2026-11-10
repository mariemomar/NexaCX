from fastapi import APIRouter

from .endpoints import auth_router , invitation_router

api_router = APIRouter()

# Include the auth router
api_router.include_router(auth_router)
api_router.include_router(invitation_router)