from functools import partial
from typing import Any
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.config import settings
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.rag.retrieve import KnowledgeRetrievalService
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore
from src.nexacx.workflows.intent import classify_intent_node
from src.nexacx.workflows import (
    auth_node,
    build_billing_workflow_node,
    build_refund_workflow_node,
    clarify_ambiguous_node,
    handle_error_node,
    policy_node,
)
from src.nexacx.workflows.state import GraphState
from src.nexacx.workflows.supervisor import route_from_supervisor, supervisor_node
from src.nexacx.tools import (
    execute_check_payment_status,
    execute_get_invoice,
)
from src.nexacx.tools.refund_tools import (
    execute_get_refund_status,
    execute_request_refund,
)



def build_nexacx_graph(
    db: AsyncSession,
    qdrant_store: QdrantKnowledgeStore,
    checkpointer: BaseCheckpointSaver | None = None,
    *,
    allow_memory_fallback: bool = False,
    structured_classifier: Any | None = None,
    retrieval_service: KnowledgeRetrievalService | None = None,
    request_refund_fn=execute_request_refund,
    get_refund_status_fn=execute_get_refund_status,
    get_invoice_fn=execute_get_invoice,
    check_payment_status_fn=execute_check_payment_status,
):
    resolved_retrieval = retrieval_service or KnowledgeRetrievalService(
        qdrant_store=qdrant_store,
        cohere_api_key=settings.COHERE_API_KEY,
        top_n=4,
        min_relevance_score=0.2,
    )

   
    workflow = StateGraph(GraphState)

    # 1. Register nodes
    workflow.add_node(
        "classify_intent",
        partial(classify_intent_node, structured_classifier=structured_classifier),
    )
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("auth_workflow", auth_node)
    workflow.add_node(
        "billing_workflow",
        build_billing_workflow_node(
            db=db,
            get_invoice_fn=get_invoice_fn,
            check_payment_status_fn=check_payment_status_fn,
        ),
    )
    workflow.add_node(
        "refund_workflow",
        build_refund_workflow_node(
            db=db,
            request_refund_fn=request_refund_fn,
            get_refund_status_fn=get_refund_status_fn,
        ),
    )
    workflow.add_node(
        "policy_node",
        partial(
            policy_node,
            retrieval_service=resolved_retrieval, 
        ),)

    workflow.add_node("clarify_ambiguous_node", clarify_ambiguous_node)
    workflow.add_node("handle_error_node", handle_error_node)

    # 2. Entry flow: START -> classify_intent -> supervisor
    workflow.add_edge(START, "classify_intent")
    workflow.add_edge("classify_intent", "supervisor")

    # 3. Conditional routing from supervisor to domain workflows / fallbacks
    workflow.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "auth_workflow": "auth_workflow",
            "billing_workflow": "billing_workflow",
            "refund_workflow": "refund_workflow",
            "policy_node": "policy_node",
            "clarify_ambiguous_node": "clarify_ambiguous_node",
            "handle_error_node": "handle_error_node",
        },
    )

    # 4. Every terminal workflow node ends the turn and saves checkpoint state
    workflow.add_edge("auth_workflow", END)
    workflow.add_edge("billing_workflow", END)
    workflow.add_edge("refund_workflow", END)
    workflow.add_edge("policy_node", END)
    workflow.add_edge("clarify_ambiguous_node", END)
    workflow.add_edge("handle_error_node", END)

    resolved_checkpointer = checkpointer
    if resolved_checkpointer is None:
        if not allow_memory_fallback:
            raise ValueError(
                "A checkpointer (such as AsyncPostgresSaver) is required unless "
                "allow_memory_fallback=True is explicitly set for tests."
            )
        resolved_checkpointer = MemorySaver()

    return workflow.compile(checkpointer=resolved_checkpointer)