import uuid
from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column , relationship
from src.nexacx.db.models.base import Base


class User(Base):
    __tablename__ = "users"

    # 1. Unique primary key for the user row
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4, 
        index=True, 
        nullable=False
    )
    
    # 2. Corrected spelling and turned into a standard column (optional: add ForeignKey)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("tenants.id") ,
        index=True, 
        nullable=False,
    )
    tenant = relationship("Tenant", back_populates="users")

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
