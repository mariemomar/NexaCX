from typing import Any, Awaitable, Callable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.workflows.state import GraphState

RequestRefundFn = Callable[..., Awaitable[dict[str, Any]]]
GetRefundStatusFn = Callable[..., Awaitable[dict[str, Any]]]


def _format_refund_response(intent: str, result: dict[str, Any]) -> tuple[str, str | None, str | None]:
    """
    Returns `(assistant_response, error_code, error_message)`.
    """
    status = result.get("status")

    if status == "pending_approval":
        req = result.get("refund_request") or {}
        amount = req.get("amount")
        currency = req.get("currency") or ""
        amount_str = f" ({amount} {currency}".strip() + ")" if amount is not None else ""
        return (
            f"Your refund request{amount_str} has been submitted (ID: `{req.get('request_id')}`) "
            f"and is now **pending human approval** by billing (`writing:billing`). "
            f"Reason recorded: *{req.get('reason')}*.",
            None,
            None,
        )

    if status == "ineligible" and result.get("reason_code") == "invoice_not_paid":
        inv_status = result.get("invoice_status") or "unpaid"
        inv_id = result.get("invoice_id")
        return (
            f"I couldn't submit a refund request because invoice `{inv_id}` has status **{inv_status}** "
            f"rather than paid. If you need help with an unpaid invoice or order instead, let me know.",
            None,
            None,
        )

    if status == "already_exists":
        return (
            f"You already have a refund request (**`{result.get('request_id')}`**) currently **pending approval** "
            f"for this item, so I didn't create a duplicate.",
            None,
            None,
        )

    if status == "ok" and intent == "get_refund_status":
        req = result.get("refund_request") or {}
        note = f" Reviewer note: *{req['reviewer_note']}*" if req.get("reviewer_note") else ""
        return (
            f"Refund request **`{req.get('request_id')}`** is currently **{req.get('refund_status')}**."
            f"{note}",
            None,
            None,
        )

    if status == "not_found":
        return (
            result.get("message") or "I couldn't find a matching refund request or record for your account.",
            None,
            None,
        )

    if status == "needs_info":
        return (
            result.get("message") or "What is the reason for your refund request?",
            None,
            None,
        )

    # Tool-level error ("error" or unexpected status)
    err_msg = result.get("message") or "Something went wrong while processing your refund request."
    return (
        "I ran into an issue handling your refund request. Please try again in a moment.",
        "REFUND_TOOL_ERROR",
        err_msg,
    )


def build_refund_workflow_node(
    db: AsyncSession,
    request_refund_fn: RequestRefundFn,
    get_refund_status_fn: GetRefundStatusFn,
):
    async def refund_workflow_node(state: GraphState) -> dict[str, Any]:
        intent = state.get("intent") or "request_refund"
        tenant_id = UUID(str(state["tenant_id"]))
        customer_id = UUID(str(state["customer_id"]))

        # Pause and ask for a reason if requesting a refund without one
        if intent == "request_refund":
            cleaned_reason = (state.get("refund_reason") or "").strip()
            if not cleaned_reason:
                prompt = "Sure—what is the reason for your refund request?"
                return {
                    "active_workflow": "refund",
                    "awaiting_slot": "refund_reason",
                    "assistant_response": prompt,
                    "messages": [{"role": "assistant", "content": prompt}],
                    "error_code": None,
                    "error_message": None,
                    "recoverable": True,
                }

            try:
                result = await request_refund_fn(
                    db=db,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    reason=cleaned_reason,
                    order_id=state.get("order_id"),
                    invoice_id=state.get("invoice_id"),
                )
            except Exception as exc:
                msg = "I encountered a system error while submitting your refund request."
                return {
                    "active_workflow": "refund",
                    "awaiting_slot": None,
                    "last_tool_result": None,
                    "assistant_response": msg,
                    "messages": [{"role": "assistant", "content": msg}],
                    "error_code": "REFUND_REQUEST_EXCEPTION",
                    "error_message": str(exc),
                    "recoverable": False,
                }

            # If needs_info came back from backend, keep awaiting_slot set
            next_slot = "refund_reason" if result.get("status") == "needs_info" else None
            reply, err_code, err_msg = _format_refund_response(intent, result)
            return {
                "active_workflow": "refund",
                "awaiting_slot": next_slot,
                "last_tool_result": result,
                "assistant_response": reply,
                "messages": [{"role": "assistant", "content": reply}],
                "error_code": err_code,
                "error_message": err_msg,
                "recoverable": err_code is None,
            }

        # Default inside refund workflow: check refund status
        try:
            result = await get_refund_status_fn(
                db=db,
                tenant_id=tenant_id,
                customer_id=customer_id,
                refund_id=state.get("refund_id"),
                invoice_id=state.get("invoice_id"),
                order_id=state.get("order_id"),
            )
        except Exception as exc:
            msg = "I encountered a system error while checking your refund status."
            return {
                "active_workflow": "refund",
                "awaiting_slot": None,
                "last_tool_result": None,
                "assistant_response": msg,
                "messages": [{"role": "assistant", "content": msg}],
                "error_code": "REFUND_STATUS_EXCEPTION",
                "error_message": str(exc),
                "recoverable": False,
            }

        reply, err_code, err_msg = _format_refund_response("get_refund_status", result)
        return {
            "active_workflow": "refund",
            "awaiting_slot": None,
            "last_tool_result": result,
            "assistant_response": reply,
            "messages": [{"role": "assistant", "content": reply}],
            "error_code": err_code,
            "error_message": err_msg,
            "recoverable": err_code is None,
        }

    return refund_workflow_node