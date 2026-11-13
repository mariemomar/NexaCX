from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class OrderCreate(BaseModel):
    customer_id: uuid.UUID
    status: Optional[str] = "pending"
    total_amount: float = Field(..., ge=0.0, description="Total order amount")
    notes: Optional[str] = None

class OrderUpdate(BaseModel):
    status: Optional[str] = None
    total_amount: Optional[float] = Field(None, ge=0.0)
    notes: Optional[str] = None

class OrderResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    status: str
    total_amount: float
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True