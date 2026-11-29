from pydantic import BaseModel , Field , ConfigDict
import uuid 
from typing import Optional
from datetime import datetime
from uuid import UUID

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

# ########### refund approval ###############

class RefundDecisionRequest(BaseModel):
    reviewer_id: Optional[UUID] = Field(
        default=None,
        description="ID of the operator/reviewer approving or rejecting the refund.",
    )
    note: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional audit note or rejection reason.",
    )
    refund_request_id : UUID
    


class RefundDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    status: str
    reason: Optional[str] = None
    updated_at: Optional[datetime] = None