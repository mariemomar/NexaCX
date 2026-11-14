from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid

class OrderTrackingCreate(BaseModel):
    status: str
    location: Optional[str] = None
    description: Optional[str] = None

class OrderTrackingResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    order_id: uuid.UUID
    status: str
    location: Optional[str] = None
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True