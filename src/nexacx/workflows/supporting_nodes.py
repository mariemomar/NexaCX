from typing import Any

from fastapi import Depends


from src.nexacx.api.v1.deps import get_qdrant_store
from src.nexacx.workflows.state import GraphState

from typing import Any

from src.nexacx.config import settings
from src.nexacx.rag.retrieve import KnowledgeRetrievalService
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore

POLICY_SYSTEM_PROMPT = """You are a policy and billing assistant for NexaCX.
Answer the user's question using ONLY the provided numbered context blocks.
Cite every factual claim inline using [1], [2], etc. matching the context block numbers.
Do not invent policy rules or thresholds that are not in the context.
If the context does not answer the question, say so clearly and explain how a billing specialist can help."""

async def auth_node(state: GraphState) -> dict[str, Any]:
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

def _latest_user_query(messages: list[Any]) -> str:
    for msg in reversed(messages):
        role = getattr(msg, "type", None) or (msg.get("role") if isinstance(msg, dict) else None)
        if role in ("human", "user"):
            content = getattr(msg, "content", None) if not isinstance(msg, dict) else msg.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
    return ""

async def policy_node(
    state: GraphState,
    *,
    retrieval_service: KnowledgeRetrievalService,
    # llm_client: Any,
    fallback_msg: str = (
        "Refund requests can be submitted for paid invoices and are reviewed by a billing specialist "
        "(`writing:billing`) before approval. Once you verify your account, I can check your invoice, "
        "payment status, or submit a refund request."
    ),
) -> dict[str, Any]:
    tenant_id = state["tenant_id"]
    query = _latest_user_query(state.get("messages", []))

    retrieval = await retrieval_service.retrieve(
        tenant_id=tenant_id,
        query=query,
        top_n=4,
        min_relevance_score=0.2,
    )

    # if retrieval.citations:
    #     user_prompt = (
    #         f"User question: {query}\n\n"
    #         f"Retrieved policy context:\n{retrieval.context_block}"
    #     )
    #     answer = await llm_client.generate(
    #         system_prompt=POLICY_SYSTEM_PROMPT,
    #         user_prompt=user_prompt,
    #     )
    #     msg = answer.strip()
    # else:
    #     msg = fallback_msg

    serialized_citations = [
        {
            "index": c.index,
            "document_id": c.document_id,
            "title": c.title,
            "category": c.category,
            "section": c.section,
            "page_number": c.page_number,
            "relevance_score": c.relevance_score,
            "snippet": c.snippet,
        }
        for c in retrieval.citations
    ]

    print(f"Policy node: Retrieved {len(serialized_citations)} citations for query: {query}")

    return {
        "active_workflow": None,
        "awaiting_slot": None,
        "citations": serialized_citations,
        "assistant_response": retrieval.context_block or fallback_msg,
        "messages": [{"role": "assistant", "content": retrieval.context_block or fallback_msg}],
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