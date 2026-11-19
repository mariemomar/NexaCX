from src.nexacx.tools.order_tools import get_order_tool, GetOrderInput
from src.nexacx.tools.payment_tools import GetPaymentInput , execute_check_payment_status
from src.nexacx.tools.invoice_tools import GetInvoiceInput , execute_get_invoice
from src.nexacx.tools.refund_tools import GetRefundInput , execute_request_refund , GetRefundStatusInput , execute_get_refund_status

from typing import Any, Dict, Optional, Union
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
import json

async def execute_tool_call(
        tool_name : str , 
        raw_arguments: Union[str, Dict[str, Any]],
        tenant_id : UUID,
        customer_id :Optional[UUID],
        db:AsyncSession
):
    if isinstance(raw_arguments, str):
        try:
            args = json.loads(raw_arguments)
        except json.JSONDecodeError:
            return json.dumps({"error" : "Invalid json arguments provided for tool call "})
    elif isinstance(raw_arguments, dict):
        args = raw_arguments
    else:
        return json.dumps({"error" : "Invalid arguments provided for tool call"})

    if tool_name == "get_order":
        if not customer_id:
            return json.dumps({"error": "Authentication required. Customer must be verified via OTP to access order details."})
        try:
            validated_input = GetOrderInput(**args)
        except Exception as e:
            return json.dumps({"error": f"Validation error: {str(e)}"})

        # 2. Execute business logic with TRUSTED context injection
        result = await get_order_tool(
            order_id=validated_input.order_id,
            customer_id=customer_id,   # Injected from session/auth, NOT LLM
            tenant_id=tenant_id,       # Injected from session/auth, NOT LLM
            db=db
        )
        return json.dumps(result)

    if tool_name == "check_payment_status":
            if not customer_id:
                return json.dumps({"error": "Authentication required. Customer must be verified via OTP to access order details."})
            try:
                validated_input = GetPaymentInput(**args)
            except Exception as e:
                return json.dumps({"error": f"Validation error: {str(e)}"})
    
            # 2. Execute business logic with TRUSTED context injection
            result = await execute_check_payment_status(
                invoice_id=validated_input.invoice_id,
                payment_id=validated_input.payment_id,
                customer_id=customer_id,   # Injected from session/auth, NOT LLM
                tenant_id=tenant_id,       # Injected from session/auth, NOT LLM
                db=db
            )
            return json.dumps(result)

    if tool_name == "get_invoice":
        if not customer_id:
            return json.dumps({"error": "Authentication required. Customer must be verified via OTP to access order details."})
        try:
            validated_input = GetInvoiceInput(**args)
        except Exception as e:
            return json.dumps({"error": f"Validation error: {str(e)}"})

        # 2. Execute business logic with TRUSTED context injection
        result = await execute_get_invoice(
            invoice_id=validated_input.invoice_id,
            customer_id=customer_id,   # Injected from session/auth, NOT LLM
            tenant_id=tenant_id,       # Injected from session/auth, NOT LLM
            db=db
        )
        return json.dumps(result)

    if tool_name == "request_refund":
        if not customer_id:
            return json.dumps({"error": "Authentication required. Customer must be verified via OTP to access order details."})
        try:
            validated_input = GetRefundInput(**args)
        except Exception as e:
            return json.dumps({"error": f"Validation error: {str(e)}"})

        # 2. Execute business logic with TRUSTED context injection
        result = await execute_request_refund(
            invoice_id=validated_input.invoice_id,
            order_id=validated_input.order_id,
            reason = validated_input.reason,
            customer_id=customer_id,   # Injected from session/auth, NOT LLM
            tenant_id=tenant_id,       # Injected from session/auth, NOT LLM
            db=db
        )
        return json.dumps(result)

    if tool_name == "get_refund_status":
        if not customer_id:
            return json.dumps({"error": "Authentication required. Customer must be verified via OTP to access order details."})
        try:
            validated_input = GetRefundStatusInput(**args)
        except Exception as e:
            return json.dumps({"error": f"Validation error: {str(e)}"})

        # 2. Execute business logic with TRUSTED context injection
        result = await execute_get_refund_status(
            invoice_id=validated_input.invoice_id,
            order_id=validated_input.order_id,
            refund_id = validated_input.refund_id,
            customer_id=customer_id,   # Injected from session/auth, NOT LLM
            tenant_id=tenant_id,       # Injected from session/auth, NOT LLM
            db=db
        )
        return json.dumps(result)

    else:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
