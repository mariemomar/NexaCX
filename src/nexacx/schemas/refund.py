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




class RefundRequestItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    invoice_id: Optional[uuid.UUID] = None
    order_id: Optional[uuid.UUID] = None
    status: str
    amount: Optional[float] = None
    currency: Optional[str] = None
    reason: Optional[str] = None
    created_at: Optional[datetime] = None


class RefundRequestListResponse(BaseModel):
    items: list[RefundRequestItem]
    total: int
    limit: int
    offset: int