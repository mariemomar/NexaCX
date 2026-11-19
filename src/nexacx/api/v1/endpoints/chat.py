from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from src.nexacx.db.session import get_db
from src.nexacx.llm.factory import LLMFactory
from src.nexacx.tools.registry import AVAILABLE_TOOLS
from src.nexacx.tools.executor import execute_tool_call
from src.nexacx.security.chat_session import decode_chat_session_token
from src.nexacx.services.chat_auth_service import get_tenant_by_widget_key
from src.nexacx.schemas import ChatRequest
from src.nexacx.config import settings

chat_router = APIRouter(prefix="/public/chat", tags=["Public Chat & AI Assistant"])

@chat_router.post("/", status_code=status.HTTP_200_OK)
async def public_chat_endpoint(
   payload:ChatRequest,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db)
):
    # Debug print to verify it arrived in your terminal
    print(f"📥 Received Authorization Header: {authorization}")

    # 1. Always resolve the tenant workspace from the widget_key
    tenant = await get_tenant_by_widget_key(payload.widget_key, db)
    tenant_id = tenant.id

    # 2. Optionally extract customer_id if a valid token is provided
    customer_id = None
    if authorization:
        scheme, _, token = authorization.partition(" ")

        if scheme.lower() == "bearer" and token.strip():
            session_data = decode_chat_session_token(token.strip())

            if session_data:
                # print("Decoded session:", session_data)

                if session_data["tenant_id"] == str(tenant_id):
                    customer_id = session_data["customer_id"]
                    # print("customer_id is : ------> " , customer_id)
                else:
                    print("Tenant ID mismatch!")

    # 3. Initialize LLM via Factory
    llm = LLMFactory.get_provider(settings.LLM_PROVIDER)

    # 4. Craft system prompt informing the model of authentication status
    auth_status = "AUTHENTICATED" if customer_id else "ANONYMOUS"
    system_prompt = (
        f"You are a helpful customer support assistant for {tenant.name}. "
        f"The current user session status is: {auth_status}. "
        "\n\nRULES FOR TOOLS:"
        "- You have access to specialized tools (like getting order status or processing refunds). "
        "- When an AUTHENTICATED user asks about their orders or order history without naming a specific order, call `get_order` with no arguments to retrieve their three most recent orders. "
        "- When they ask about a specific order and provide its order ID, call `get_order` with that order_id. Never ask them for an order ID just to retrieve recent orders. "
        "- NEVER tell an authenticated user to check a website dashboard or mobile app for their order history if a tool is available; always invoke the tool to fetch real data from the database. "
        "- If the user is ANONYMOUS and asks for private data, politely ask for their email to send a verification code."
    )

    messages = [{"role": "user", "content": payload.message}]

    # 5. Generate initial response from LLM
    response = await llm.generate(
        messages=messages,
        system_prompt=system_prompt,
        tools=AVAILABLE_TOOLS
    )

    # 6. Handle Tool Calls if requested by the LLM
    if response.tool_calls:
        tool_call = response.tool_calls[0]
        tool_name = tool_call["name"]
        raw_args = tool_call["arguments"]

        # Enforce authentication check at the executor level for private tools
        if not customer_id and tool_name in ["get_order", "check_payment_status" , "get_invoice" , "request_refund" , "get_refund_status"]:
            return {
                "response": "To look up your personal orders or handle refunds, I need to verify your identity first. Please provide your email address so I can send you a secure verification code."
            }

        # Execute tool safely with trusted context
        tool_result_json = await execute_tool_call(
            tool_name=tool_name,
            raw_arguments=raw_args,
            customer_id=customer_id,
            tenant_id=tenant_id,
            db=db
        )

        messages.append({
            "role": "assistant",
            "content": response.content or "",
            "tool_calls": [tool_call]
        })
        messages.append({
            "role": "tool",
            "content": tool_result_json,
            "tool_call_id": tool_call["id"]
        })

        final_response = await llm.generate(
            messages=messages,
            system_prompt=system_prompt
        )
        return {"response of tool call": final_response.content}

    return {"response": response.content}