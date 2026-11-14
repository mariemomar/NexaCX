from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class InvoiceCreate(BaseModel):
    customer_id: uuid.UUID
    order_id: Optional[uuid.UUID] = None
    invoice_number: str
    total_amount: float = Field(..., ge=0.0)
    status: Optional[str] = "draft"
    due_date: Optional[datetime] = None

class InvoiceResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    order_id: Optional[uuid.UUID] = None
    invoice_number: str
    status: str
    total_amount: float
    due_date: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class InvoiceUpdateStatus(BaseModel):
    status: str = Field(..., description="New status: draft, issued, paid, or void")