from pydantic import BaseModel, EmailStr , Field
from typing import Optional
import uuid

class UserRegister(BaseModel):
    email: EmailStr
    password: str= Field(..., min_length=8, max_length=128)
    tenant_id: uuid.UUID

class UserLogin(BaseModel):
    email: EmailStr
    password: str= Field(..., min_length=8, max_length=128)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"