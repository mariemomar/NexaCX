from typing import Literal , Annotated , Any
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


IntentType = Literal[  # asking for the specific action
    "get_invoice",
    "check_payment_status",
    "request_refund",
    "get_refund_status",
    "auth_otp",
    "general_policy",
    "ambiguous",
    "unknown",
]

WorkflowType = Literal[ # which sub-graph
    "billing",
    "refund",
    "auth"
] | None

AwaitingSlotType = Literal[ # what single missinig input assistant asks user to provide
    "refund_reason",
    "target_reference",
    "otp_email",
    "otp_code"
] | None

class CitationItem(TypedDict):
    index: int
    document_id: str
    title: str
    category: str
    section: str | None
    page_number: int | None
    relevance_score: float
    snippet: str

class GraphState(TypedDict):
    messages : Annotated[list[dict[str , Any]] , add_messages]

    # identity
    tenant_id : str
    customer_id : str | None
    is_authenticated : bool

    intent: IntentType | None
    active_workflow: WorkflowType
    awaiting_slot: AwaitingSlotType

    # entities for billing and refund
    invoice_id : str | None
    order_id : str | None
    refund_id : str | None
    payment_id : str | None
    refund_reason : str | None

    # RAG retrieval & citations
    rag_category: str | None
    citations: list[CitationItem]

    # latest tool output and final response
    last_tool_result: dict[str , Any] | None
    assistant_response : str | None

    # workflow error state
    error_code : str | None
    error_message : str | None
    recoverable : bool