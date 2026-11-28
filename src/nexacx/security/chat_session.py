from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import jwt
from passlib.context import CryptContext
from uuid import uuid4
from src.nexacx.config import settings


SECRET_KEY =  getattr(settings, "SECRET_KEY", "default_secret_key")
ALGORITHM = settings.TOKEN_ALGORITHM 
SESSION_EXPIRE_HOURS = settings.SESSION_EXPIRE_HOURS

# Password context for secure OTP hashing
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

def create_chat_session_jwt(customer_id: str, tenant_id: str) -> str:
    """Creates a signed JWT session token for the verified chat user."""
    expire = datetime.now(timezone.utc) + timedelta(
        hours=SESSION_EXPIRE_HOURS
    )
    payload = {
        "sub": str(customer_id),
        "customer_id": str(customer_id),
        "tenant_id": str(tenant_id),
        "session_id": str(uuid4()),
        "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_chat_session_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        customer_id = payload.get("customer_id")
        tenant_id = payload.get("tenant_id")
        session_id = payload.get("session_id")

        if not customer_id or not tenant_id:
            print("JWT: Missing customer_id or tenant_id")
            return None

        # print("JWT successfully decoded!")

        return {
            "customer_id": customer_id,
            "tenant_id": tenant_id,
            "session_id" : session_id
        }

    except jwt.ExpiredSignatureError:
        print("JWT ERROR: Token expired")

    except jwt.InvalidSignatureError:
        print("JWT ERROR: Invalid signature")

    except jwt.PyJWTError as e:
        print(f"JWT ERROR: {type(e).__name__}: {e}")

    return None