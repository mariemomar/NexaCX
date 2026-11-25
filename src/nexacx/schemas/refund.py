from pydantic import BaseModel , Field , ConfigDict
import uuid 
from typing import Optional
from datetime import datetime

class RefundCreate(BaseModel):
    payment_transaction_id : uuid.UUID
    amount: float = Field(... , gt=0.0 , description="refund amount should be greater than zero")
    reason : Optional[str] = Field(None)

class RefundResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    invoice_id: uuid.UUID
    payment_transaction_id: uuid.UUID
    amount: float
    currency: str
    reason: Optional[str] = None
    status: str
    gateway_refund_reference: Optional[str] = None
    remaining_refundable_amount: float
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
