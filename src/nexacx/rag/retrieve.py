from dataclasses import dataclass
from uuid import UUID

from src.nexacx.rag.cohere_client import CohereRAGClient
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore, RetrievedChunk


@dataclass
class Citation:
    index: int
    document_id: str
    title: str
    category: str
    section: str | None
    page_number: int | None
    relevance_score: float
    text: str
    snippet: str


@dataclass
class RetrievalResult:
    query: str
    tenant_id: str
    citations: list[Citation]
    context_block: str
    candidate_count: int


def _make_snippet(text: str, max_len: int = 220) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def format_citations_context(citations: list[Citation]) -> str:
    if not citations:
        return ""
    blocks: list[str] = []
    for cite in citations:
        loc_parts: list[str] = [f"Document: {cite.title}"]
        if cite.section:
            loc_parts.append(f"Section: {cite.section}")
        if cite.page_number is not None:
            loc_parts.append(f"Page: {cite.page_number}")
        header = f"[{cite.index}] " + " | ".join(loc_parts)
        blocks.append(f"{header}\n{cite.text}")
    return "\n\n---\n\n".join(blocks)


class KnowledgeRetrievalService:
    def __init__(
        self,
        *,
        qdrant_store: QdrantKnowledgeStore,
        cohere_api_key: str | None = None,
        candidate_limit: int = 20,
        top_n: int = 5,
        min_relevance_score: float = 0.2,
    ) -> None:
        self.qdrant_store = qdrant_store
        self.cohere_api_key = cohere_api_key
        self.candidate_limit = candidate_limit
        self.top_n = top_n
        self.min_relevance_score = min_relevance_score

    async def retrieve(
        self,
        *,
        tenant_id: UUID | str,
        query: str,
        category: str | None = None,
        document_ids: list[str] | None = None,
        top_n: int | None = None,
        min_relevance_score: float | None = None,
    ) -> RetrievalResult:
        cleaned_query = query.strip()
        if not cleaned_query:
            raise ValueError("Search query cannot be empty.")

        tenant_str = str(tenant_id).strip()
        final_top_n = top_n if top_n is not None else self.top_n
        score_cutoff = (
            min_relevance_score
            if min_relevance_score is not None
            else self.min_relevance_score
        )

        rag_client = CohereRAGClient(
            api_key=self.cohere_api_key,
        )

        # 1. Embed query with tenant check
        query_vector = await rag_client.embed_query(
            query=cleaned_query,
        )

        # 2. Hybrid search (dense + BM25 RRF) filtered strictly by tenant_id
        candidates: list[RetrievedChunk] = await self.qdrant_store.hybrid_search(
            tenant_id=tenant_str,
            query_text=cleaned_query,
            query_dense_vector=query_vector,
            prefetch_limit=self.candidate_limit,
            limit=self.candidate_limit,
            category=category,
            document_ids=document_ids,
        )

        if not candidates:
            return RetrievalResult(
                query=cleaned_query,
                tenant_id=tenant_str,
                citations=[],
                context_block="",
                candidate_count=0,
            )

        # 3. Rerank candidates using Cohere rerank-v3.5
        reranked = await rag_client.rerank(
            query=cleaned_query,
            documents=[c.text for c in candidates],
            top_n=final_top_n,
        )

        citations: list[Citation] = []
        for orig_idx, rel_score in reranked:
            if rel_score < score_cutoff:
                continue
            chunk = candidates[orig_idx]
            citation_num = len(citations) + 1
            citations.append(
                Citation(
                    index=citation_num,
                    document_id=chunk.document_id,
                    title=chunk.title,
                    category=chunk.category,
                    section=chunk.section,
                    page_number=chunk.page_number,
                    relevance_score=rel_score,
                    text=chunk.text,
                    snippet=_make_snippet(chunk.text),
                )
            )

        return RetrievalResult(
            query=cleaned_query,
            tenant_id=tenant_str,
            citations=citations,
            context_block=format_citations_context(citations),
            candidate_count=len(candidates),
        )