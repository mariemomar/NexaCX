from typing import Literal, Any

from .state import GraphState
from .intent import ACCOUNT_REQUIRED_INTENTS


SupervisorRoute = Literal[
    "auth_workflow",
    "billing_workflow",
    "refund_workflow",
    "policy_node",
    "clarify_ambiguous_node",
    "handle_error_node",
]


async def supervisor_node(state: GraphState) -> dict[str, Any]:
    """
    Central coordinator that normalizes `active_workflow` based on `intent`,
    authentication state, and any active error state.
    """
    if state.get("error_code") and not state.get("recoverable", True):
        return {"active_workflow": None}

    intent = state.get("intent") or "unknown"
    is_authenticated = bool(state.get("is_authenticated"))

    if intent in ACCOUNT_REQUIRED_INTENTS and not is_authenticated:
        return {"active_workflow": "auth"}

    if intent in {"get_invoice", "check_payment_status"}:
        return {"active_workflow": "billing"}

    if intent in {"request_refund", "get_refund_status"}:
        return {"active_workflow": "refund"}

    if intent == "auth_otp":
        return {"active_workflow": "auth"}

    return {"active_workflow": None}


def route_from_supervisor(state: GraphState) -> SupervisorRoute:
    """
    Deterministic conditional edge function used with `add_conditional_edges("supervisor", route_from_supervisor, ...)`.
    """
    if state.get("error_code") and not state.get("recoverable", True):
        return "handle_error_node"

    intent = state.get("intent") or "unknown"
    is_authenticated = bool(state.get("is_authenticated"))

    if intent in ACCOUNT_REQUIRED_INTENTS and not is_authenticated:
        return "auth_workflow"

    if intent == "auth_otp":
        return "auth_workflow"

    if intent in {"get_invoice", "check_payment_status"}:
        return "billing_workflow"

    if intent in {"request_refund", "get_refund_status"}:
        return "refund_workflow"

    if intent == "general_policy":
        return "policy_node"

    # Both "ambiguous" and "unknown" route safely to clarification/fallback without touching DB tools
    return "clarify_ambiguous_node"