from datetime import datetime, timedelta, timezone
import secrets
from fastapi import Depends, HTTPException, APIRouter, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models.otp import ChatOTPVerification
from src.nexacx.schemas import RequestOTP , VerifyOTP
from src.nexacx.db.session import get_db
from src.nexacx.security.chat_session import pwd_context, create_chat_session_jwt
from src.nexacx.services.chat_auth_service import (
    get_tenant_by_widget_key,
    get_customer_by_email_and_tenant,
    get_latest_valid_otp
)

otp_router = APIRouter(prefix="/public/chat", tags=["OTP Management"])

@otp_router.post("/request-otp", status_code=status.HTTP_200_OK)
async def request_otp(
    payload: RequestOTP,
    db: AsyncSession = Depends(get_db)
):
    # 1. Resolve tenant from widget_key
    tenant = await get_tenant_by_widget_key(payload.widget_key, db)
    
    # 2. Find customer strictly within this tenant
    customer = await get_customer_by_email_and_tenant(payload.email, tenant.id, db)
    print("___________>>>",customer.email , customer.id)
    if not customer:
        # Security tip: Return a generic success message even if email doesn't exist 
        # to prevent user enumeration attacks.
        return {"message": "If the email exists, a verification code has been sent."}

    # 3. Generate a secure 6-digit OTP
    raw_otp = "".join([str(secrets.randbelow(10)) for _ in range(6)])
    print(f"==========================================")
    print(f"🔑 DEBUG OTP CODE FOR {payload.email}: {raw_otp}")
    print(f"==========================================")

    hashed_otp = pwd_context.hash(raw_otp)
    
    # 4. Save to DB with 5-minute expiry
    expires = datetime.now(timezone.utc) + timedelta(minutes=5)
    otp_record = ChatOTPVerification(
        tenant_id=tenant.id,
        customer_id=customer.id,
        code_hash=hashed_otp,
        expires_at=expires
    )
    db.add(otp_record)
    await db.commit()

    # 5. Trigger email dispatch in background (e.g., Celery or FastAPI BackgroundTasks)
    # await send_email_task.delay(email, raw_otp)

    return {"message": "Verification code sent to your email."}


@otp_router.post("/verify-otp", status_code=status.HTTP_200_OK)
async def verify_otp(
    payload:VerifyOTP,
    db: AsyncSession = Depends(get_db)
):
    # 1. Validate tenant and customer
    tenant = await get_tenant_by_widget_key(payload.widget_key, db)
    customer = await get_customer_by_email_and_tenant(payload.email, tenant.id, db)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification attempt."
        )
    
    # 2. Fetch latest active OTP for this customer
    otp_record = await get_latest_valid_otp(customer.id, db)
    if (
            not otp_record
            or datetime.now(timezone.utc) > otp_record.expires_at
            or otp_record.is_used
        ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Invalid or expired verification code."
        )

    # 3. Verify code match using passlib
    if not pwd_context.verify(payload.code, otp_record.code_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Incorrect verification code."
        )

    # 4. Mark OTP as used to prevent replay attacks
    otp_record.is_used = True
    await db.commit()

    # 5. Issue the Authenticated Chat Session Token (JWT)
    session_token = create_chat_session_jwt(customer_id=str(customer.id), tenant_id=str(tenant.id))

    return {
        "message": "Identity verified successfully.",
        "chat_session_token": session_token
    }