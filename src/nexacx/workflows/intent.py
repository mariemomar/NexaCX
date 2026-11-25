from src.nexacx.workflows.state import IntentType , AwaitingSlotType , WorkflowType, GraphState

from pydantic import BaseModel , Field
from typing import Any
import re

class IntentClassificationResult(BaseModel):
    intent: IntentType
    active_workflow: WorkflowType = Field(default=None)
    invoice_id : str | None = Field(default=None)
    refund_id : str | None = Field(default=None)
    order_id : str | None = Field(default=None)
    payment_id : str | None = Field(default=None)
    refund_reason : str | None = Field(default=None)
    confidence: float = Field(default=0.0 , ge=0.0 , le=1.0)
    clarification_options: list[str] = Field(
        default_factory=list,
        description="short options if intent is ambiguous."
    )

INTENT_TO_WORKFLOW: dict[str, WorkflowType] = {
    "get_invoice": "billing",
    "check_payment_status": "billing",
    "request_refund": "refund",
    "get_refund_status": "refund",
    "auth_otp": "auth",
    "general_policy": None,
    "ambiguous": None,
    "unknown": None,
}

ACCOUNT_REQUIRED_INTENTS = {
    "get_invoice",
    "check_payment_status",
    "request_refund",
    "get_refund_status",
}
UUID_PATTERN = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)

def _extract_latest_user_text(messages: list[dict[str, Any]]) -> str:
    for msg in reversed(messages):
        role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "type", None)
        if role in ("user", "human"):
            content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
            if isinstance(content, str):
                return content.strip()
    return ""

# classify the intent

async def classify_intent_node(
        state:GraphState,
        structured_classifier: Any | None = None
)-> dict[str , Any]:
    user_text = _extract_latest_user_text(state.get("messages") or [])
    if not user_text:
        return {
            "intent": "unknown",
            "active_workflow": state.get("active_workflow"),
            "error_code": "EMPTY_MESSAGE",
            "error_message": "No user message found in state.",
            "recoverable": True,
        }

    awaiting_slot : AwaitingSlotType = state.get("awaiting_slot")
    print("awaiting slot in intent file is : " , awaiting_slot)
    active_workflow : WorkflowType = state.get("active_workflow")
    lowered = user_text.lower()

    if awaiting_slot and lowered in {"cancel", "nevermind", "never mind", "stop", "reset"}:
        return {
            "intent": "unknown",
            "active_workflow": None,
            "awaiting_slot": None,
            "refund_reason": None,
            "error_code": None,
            "error_message": None,
        }

    if awaiting_slot == "refund_reason":
        return {
            "intent": "request_refund",
            "active_workflow": "refund",
            "refund_reason": user_text,
            "awaiting_slot": None,
            "error_code": None,
            "error_message": None,
        }

    if awaiting_slot == "otp_code":
        return {
            "intent": "auth_otp",
            "active_workflow": "auth",
            "awaiting_slot": None,
            "error_code": None,
            "error_message": None,
        }

    if awaiting_slot == "otp_email":
        return {
            "intent": "auth_otp",
            "active_workflow": "auth",
            "awaiting_slot": "otp_code",
            "error_code": None,
            "error_message": None,
        }

    uuids_found = UUID_PATTERN.findall(user_text)
    fallback_invoice_id = state.get("invoice_id")
    fallback_order_id = state.get("order_id")
    if uuids_found and "invoice" in lowered and not fallback_invoice_id:
        fallback_invoice_id = uuids_found[0]
    elif uuids_found and "order" in lowered and not fallback_order_id:
        fallback_order_id = uuids_found[0]

    if structured_classifier is not None:
        print("classifier from intent file ")
        try:
            print("try statement")
            prompt = (
                "Classify the customer's support intent into one of: "
                "get_invoice, check_payment_status, request_refund, get_refund_status, "
                "auth_otp, general_policy, ambiguous, unknown.\n"
                "Use 'ambiguous' if the request could reasonably map to two actions "
                "(e.g., checking billing vs payment vs refund without clarity).\n"
                f"Current workflow: {active_workflow}\n"
                f"Customer message: {user_text}"
            )
            print("after prompt")
            result: IntentClassificationResult = await structured_classifier.ainvoke(prompt)
            print("results of intent classifier in intent file is : " , result)
            resolved_workflow = result.active_workflow or INTENT_TO_WORKFLOW.get(result.intent)
            return {
                "intent": result.intent,
                "active_workflow": resolved_workflow,
                "invoice_id": result.invoice_id or fallback_invoice_id,
                "order_id": result.order_id or fallback_order_id,
                "refund_id": result.refund_id or state.get("refund_id"),
                "refund_reason": result.refund_reason or state.get("refund_reason"),
                "error_code": None,
                "error_message": None,
            }
        except Exception as exc:
            print("exception from the intent file" , exc)
            return {
                "intent": "unknown",
                "active_workflow": active_workflow,
                "error_code": "INTENT_CLASSIFICATION_FAILED",
                "error_message": str(exc),
                "recoverable": True,
            }

    # Lightweight keyword fallback if no classifier client is passed yet
    if "refund status" in lowered or "status of my refund" in lowered:
        inferred: IntentType = "get_refund_status"
    elif "refund" in lowered:
        inferred = "request_refund"
    elif "payment" in lowered or "paid" in lowered or "charge" in lowered:
        inferred = "check_payment_status"
    elif "invoice" in lowered or "bill" in lowered:
        inferred = "get_invoice"
    elif "otp" in lowered or "verify" in lowered or "log in" in lowered or "login" in lowered:
        inferred = "auth_otp"
    elif "policy" in lowered or "how do refunds work" in lowered:
        inferred = "general_policy"
    elif len(lowered.split()) <= 2:
        inferred = "ambiguous"
    else:
        inferred = "unknown"

    return {
        "intent": inferred,
        "active_workflow": INTENT_TO_WORKFLOW.get(inferred),
        "invoice_id": fallback_invoice_id,
        "order_id": fallback_order_id,
        "error_code": None,
        "error_message": None,
    }
    

