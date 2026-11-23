from typing import Any


from src.nexacx.workflows.state import GraphState

async def auth_workflow_node(state: GraphState) -> dict[str, Any]:
    if state.get("is_authenticated"):
        msg = "Your account is already verified. How can I help with your billing or refund?"
        return {
            "active_workflow": None,
            "awaiting_slot": None,
            "assistant_response": msg,
            "messages": [{"role": "assistant", "content": msg}],
        }

    if state.get("awaiting_slot") == "otp_code":
        msg = "Please enter the verification code sent to your email so I can access your account."
    else:
        msg = "To check your invoices, payments, or refunds, please verify your account via email OTP first."

    return {
        "active_workflow": "auth",
        "awaiting_slot": "otp_code",
        "assistant_response": msg,
        "messages": [{"role": "assistant", "content": msg}],
    }


async def policy_node(state: GraphState) -> dict[str, Any]:
    msg = (
        "Refund requests can be submitted for paid invoices and are reviewed by a billing specialist "
        "(`writing:billing`) before approval. Once you verify your account, I can check your invoice, "
        "payment status, or submit a refund request."
    )
    return {
        "active_workflow": None,
        "awaiting_slot": None,
        "assistant_response": msg,
        "messages": [{"role": "assistant", "content": msg}],
    }


async def clarify_ambiguous_node(state: GraphState) -> dict[str, Any]:
    msg = (
        "Could you clarify what you'd like to do? For example, I can help you "
        "**check an invoice**, **check a payment status**, **request a refund**, "
        "or **check a refund status**."
    )
    return {
        "active_workflow": None,
        "awaiting_slot": None,
        "assistant_response": msg,
        "messages": [{"role": "assistant", "content": msg}],
    }


async def handle_error_node(state: GraphState) -> dict[str, Any]:
    msg = state.get("assistant_response") or (
        "Sorry, something went wrong while processing your request. Please try again later."
    )
    return {
        "active_workflow": None,
        "awaiting_slot": None,
        "assistant_response": msg,
        "messages": [{"role": "assistant", "content": msg}],
    }