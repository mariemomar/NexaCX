from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class PaymentProcessRequest(BaseModel):
    invoice_id: uuid.UUID
    amount: float = Field(..., gt=0.0)
    simulate_outcome: str = Field("succeeded", description="Choose 'succeeded' or 'failed'")

class PaymentTransactionResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    invoice_id: uuid.UUID
    amount: float
    currency: str
    status: str
    gateway_reference: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True