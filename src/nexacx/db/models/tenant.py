from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from src.nexacx.db.models import Base
import uuid
from sqlalchemy.dialects.postgresql import UUID


class Tenant(Base):
    __tablename__ = "tenants"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True, nullable=False)
    name = Column(String(255), unique=True, index=True, nullable=False)
    status = Column(String(50), index=True, nullable=False)

    # Relationship to User model
    users = relationship("User", back_populates="tenant")


