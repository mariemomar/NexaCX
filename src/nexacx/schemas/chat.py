from pydantic import BaseModel , EmailStr

class ChatRequest(BaseModel):
    message: str
    widget_key: str

class RequestOTP(BaseModel):
    widget_key:str
    email:EmailStr

class VerifyOTP(BaseModel):
    widget_key:str
    email:EmailStr
    code : str
