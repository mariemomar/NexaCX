from pydantic import BaseModel, EmailStr , Field
from typing import Optional
import uuid

class UserRegister(BaseModel):
    email: EmailStr
    password: str= Field(..., min_length=8, max_length=128)
    tenant_name: str = Field(..., min_length=2, max_length=100)

class UserLogin(BaseModel):
    email: EmailStr
    password: str= Field(..., min_length=8, max_length=128)

class TokenResponse(BaseModel):
    access_token: str
    refresh_token : str 
    token_type: str = "bearer"

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class UserResponse(BaseModel):
    email: str
    tenant_name: str
    widget_key : str
    tenant_id : uuid.UUID