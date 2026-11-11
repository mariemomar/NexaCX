from pydantic import BaseModel, EmailStr , Field

class InviteRequest(BaseModel):
    email : EmailStr
    role_name : str

class AcceptInvitationRequest(BaseModel):
    token:str
    password:str= Field(..., min_length=8, max_length=128)

class DeleteMemberRequest(BaseModel):
    email: EmailStr