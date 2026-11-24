from pydantic import BaseModel , EmailStr
from typing import Optional

class ChatRequest(BaseModel):
    message: str
    widget_key: str
    session_id : Optional[str] = None

class RequestOTP(BaseModel):
    widget_key:str
    email:EmailStr

class VerifyOTP(BaseModel):
    widget_key:str
    email:EmailStr
    code : str
