from src.nexacx.workflows.state import IntentType , AwaitingSlotType , WorkflowType

from pydantic import BaseModel , Field
import re

class IntentClassificationResul(BaseModel):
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
