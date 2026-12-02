from fastapi import APIRouter, Depends, Header, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import uuid4

from src.nexacx.db.session import get_db
from src.nexacx.security.chat_session import decode_chat_session_token
from src.nexacx.services.chat_auth_service import get_tenant_by_widget_key
from src.nexacx.schemas import ChatRequest
from src.nexacx.workflows import StructuredIntentClassifier
from src.nexacx.workflows import build_nexacx_graph

chat_router = APIRouter(prefix="/public/chat", tags=["Public Chat & AI Assistant"])

@chat_router.post("/", status_code=status.HTTP_200_OK)
async def public_chat_endpoint(
    payload:ChatRequest,
    request: Request,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db)
):

    # 1. Always resolve the tenant workspace from the widget_key
    tenant = await get_tenant_by_widget_key(payload.widget_key, db)
    tenant_id = tenant.id

    # 2. Optionally extract customer_id if a valid token is provided
    customer_id = None
    thread_id  = str(uuid4())
    if authorization:
        scheme, _, token = authorization.partition(" ")

        if scheme.lower() == "bearer" and token.strip():
            session_data = decode_chat_session_token(token.strip())

            if session_data:

                if session_data["tenant_id"] == str(tenant_id):
                    customer_id = session_data["customer_id"]
                else:
                    print("Tenant ID mismatch!")

                if session_data.get("session_id"):
                    thread_id = str(session_data["session_id"])

    classifier = StructuredIntentClassifier()
    checkpointer = getattr(request.app.state , "checkpointer" , None)

    qdrant_store = getattr(request.app.state, "qdrant_store", None)
    if qdrant_store is None:
        raise ValueError("Qdrant store is not initialized")

    graph = build_nexacx_graph(
        db=db,
        qdrant_store=qdrant_store,
        checkpointer=checkpointer,
        structured_classifier=classifier,
    )

    # 5. Invoke the graph using a session/thread ID
    final_state = await graph.ainvoke(
        {
            "messages": [{"role": "user", "content": payload.message}],
            "tenant_id": str(tenant_id),
            "customer_id": str(customer_id) if customer_id else None,
            "is_authenticated": customer_id is not None,
        },
        config={"configurable": {"thread_id": thread_id}},
    )

    # 6. Return the assistant reply + thread/session ID for the next turn
    return {
        "user_message" : payload.message,
        "session_id": thread_id,
        "reply": final_state.get("assistant_response") or "",
        "intent": final_state.get("intent"),
        "active_workflow": final_state.get("active_workflow"),
        "awaiting_slot": final_state.get("awaiting_slot"),
        "error_code": final_state.get("error_code"),
    }
   
    
    