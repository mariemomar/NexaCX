from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.api.v1.deps import get_current_user, require_permission
from src.nexacx.db.models import User
from src.nexacx.db.models.audit import AuditEvent
from src.nexacx.db.session import get_db

audit_router = APIRouter(prefix="/audit", tags=["Audit Trail"])


@audit_router.get("/events")
async def list_audit_events(
    limit: int = Query(50, ge=1, le=200),
    before: datetime | None = None,
    action: str | None = None,
    current_user: User = Depends(require_permission("audit:read")),
    db: AsyncSession = Depends(get_db),
):
    query = select(AuditEvent).where(AuditEvent.tenant_id == current_user.tenant_id)
    if before:
        query = query.where(AuditEvent.created_at < before)
    if action:
        query = query.where(AuditEvent.action == action)
    rows = (await db.execute(query.order_by(AuditEvent.created_at.desc()).limit(limit))).scalars().all()
    return [{"id": str(e.id), "created_at": e.created_at.isoformat(), "actor_id": str(e.actor_id) if e.actor_id else None,
             "action": e.action, "resource_type": e.resource_type, "resource_id": e.resource_id,
             "outcome": e.outcome, "details": e.details, "ip_address": e.ip_address} for e in rows]
