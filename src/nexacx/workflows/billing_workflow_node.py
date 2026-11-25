from typing import Any, Awaitable, Callable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.workflows.state import GraphState

GetInvoiceFn = Callable[..., Awaitable[dict[str, Any]]]
CheckPaymentStatusFn = Callable[..., Awaitable[dict[str, Any]]]


def _format_billing_response(intent: str, result: dict[str, Any]) -> tuple[str, str | None, str | None]:
    status = result.get("status")

    if status == "ok" and intent == "get_invoice":
        inv = result.get("invoice") or result
        return (
            f"Invoice **`{inv.get('invoice_id') or inv.get('id')}`** has status "
            f"**{inv.get('status')}** for amount = **{inv.get('amount')} {inv.get('currency') or ''}**.".strip(),
            None,
            None,
        )

    if status == "ok":
        payment_status = result.get("payment_status") or result.get("status")
        inv_id = result.get("invoice_id")
        return (
            f"Payment status for invoice **`{inv_id}`** is **{payment_status}**.",
            None,
            None,
        )

    if status in {"unpaid", "no_payment", "not_found"}:
        return (
            result.get("message") or "No matching billing or payment record was found for your account.",
            None,
            None,
        )

    err_msg = result.get("message") or "Failed to look up billing information."
    return (
        "I had trouble retrieving your billing details right now. Please try again shortly.",
        "BILLING_TOOL_ERROR",
        err_msg,
    )


def build_billing_workflow_node(
    db: AsyncSession,
    get_invoice_fn: GetInvoiceFn,
    check_payment_status_fn: CheckPaymentStatusFn,
):
    async def billing_workflow_node(state: GraphState) -> dict[str, Any]:
        intent = state.get("intent") or "get_invoice"
        tenant_id = UUID(str(state["tenant_id"]))
        customer_id = UUID(str(state["customer_id"]))

        try:
            if intent == "check_payment_status":
                result = await check_payment_status_fn(
                    db=db,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    invoice_id=state.get("invoice_id"),
                )
            else:
                result = await get_invoice_fn(
                    db=db,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    invoice_id=state.get("invoice_id"),
                )
        except Exception as exc:
            msg = "I ran into a system error while looking up your billing records."
            return {
                "active_workflow": "billing",
                "awaiting_slot": None,
                "last_tool_result": None,
                "assistant_response": msg,
                "messages": [{"role": "assistant", "content": msg}],
                "error_code": "BILLING_WORKFLOW_EXCEPTION",
                "error_message": str(exc),
                "recoverable": False,
            }

        reply, err_code, err_msg = _format_billing_response(intent, result)
        return {
            "active_workflow": "billing",
            "awaiting_slot": None,
            "last_tool_result": result,
            "assistant_response": reply,
            "messages": [{"role": "assistant", "content": reply}],
            "error_code": err_code,
            "error_message": err_msg,
            "recoverable": err_code is None,
        }

    return billing_workflow_node