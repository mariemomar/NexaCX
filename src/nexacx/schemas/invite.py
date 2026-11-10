from pydantic import BaseModel, EmailStr , Field

class InviteRequest(BaseModel):
    email : EmailStr
    role_name : str