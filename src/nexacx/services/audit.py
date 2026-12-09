import hashlib
import json

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models.audit import AuditEvent, IdempotencyRecord


def record_audit(db: AsyncSession, *, tenant_id, actor_id, action: str,
                 resource_type: str, resource_id=None, details=None,
                 request: Request | None = None) -> None:
    """Stage a minimal audit event in the caller's transaction."""
    forwarded = request.headers.get("x-forwarded-for") if request else None
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request and request.client else None)
    db.add(AuditEvent(
        tenant_id=tenant_id, actor_id=actor_id, action=action,
        resource_type=resource_type, resource_id=str(resource_id) if resource_id else None,
        details=details or {}, ip_address=ip,
    ))


def request_fingerprint(payload) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


async def replay_idempotent(db: AsyncSession, *, tenant_id, operation: str,
                            key: str | None, fingerprint: str):
    if not key:
        raise HTTPException(status_code=400, detail="Idempotency-Key header is required.")
    if len(key) > 255:
        raise HTTPException(status_code=400, detail="Idempotency-Key must be at most 255 characters.")
    row = (await db.execute(select(IdempotencyRecord).where(
        IdempotencyRecord.tenant_id == tenant_id,
        IdempotencyRecord.operation == operation,
        IdempotencyRecord.key == key,
    ))).scalar_one_or_none()
    if row:
        if row.request_hash != fingerprint:
            raise HTTPException(status_code=409, detail="Idempotency key was already used with a different request.")
        if row.response_body is None:
            raise HTTPException(status_code=409, detail="An operation with this idempotency key is still in progress.")
        return row.response_status, row.response_body
    return None


def save_idempotency(db: AsyncSession, *, tenant_id, operation: str,
                     key: str, fingerprint: str, status_code: int, body: dict) -> None:
    db.add(IdempotencyRecord(tenant_id=tenant_id, operation=operation, key=key,
                             request_hash=fingerprint, response_status=status_code,
                             response_body=body))
