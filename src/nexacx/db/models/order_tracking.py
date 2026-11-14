from sqlalchemy import Column, String, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from src.nexacx.db.models import Base

class OrderTrackingEvent(Base):
    __tablename__ = "order_tracking_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    
    status = Column(String, nullable=False) # e.g., "shipped", "out_for_delivery"
    location = Column(String, nullable=True) # e.g., "Distribution Center - Chicago, IL"
    description = Column(String, nullable=True) # e.g., "Package scanned and left facility"
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    order = relationship("Order", back_populates="tracking_events")