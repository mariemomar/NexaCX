import os
from typing import Sequence
import cohere
from src.nexacx.config import settings
from src.nexacx.resilience import provider_retry

class CohereRAGClient:
    EMBED_MODEL = settings.EMBED_MODEL
    EMBED_DIM = settings.EMBED_DIM
    RERANK_MODEL = settings.RERANK_MODEL

    def __init__(self, api_key: str | None = None) -> None:
        key = api_key or os.getenv("COHERE_API_KEY")
        if not key:
            raise ValueError("COHERE_API_KEY is not set.")
        self._client = cohere.AsyncClientV2(api_key=key)

    @provider_retry(max_attempts=4, min_wait=1.0, max_wait=16.0)
    async def embed_documents(self, texts: Sequence[str], batch_size: int = 96) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = list(texts[start : start + batch_size])
            res = await self._client.embed(
                model=self.EMBED_MODEL,
                texts=batch,
                input_type="search_document",
                embedding_types=["float"],
            )
            vectors.extend(res.embeddings.float_)
        return vectors

    @provider_retry(max_attempts=4, min_wait=1.0, max_wait=16.0)
    async def embed_query(self, query: str) -> list[float]:
        res = await self._client.embed(
            model=self.EMBED_MODEL,
            texts=[query],
            input_type="search_query",
            embedding_types=["float"],
        )
        return res.embeddings.float_[0]

    @provider_retry(max_attempts=4, min_wait=1.0, max_wait=16.0)
    async def rerank(
        self,
        query: str,
        documents: Sequence[str],
        top_n: int = 5,
    ) -> list[tuple[int, float]]:
        """Returns list of (original_index, relevance_score) sorted by relevance."""
        if not documents:
            return []
        res = await self._client.rerank(
            model=self.RERANK_MODEL,
            query=query,
            documents=list(documents),
            top_n=min(top_n, len(documents)),
        )
        return [(item.index, float(item.relevance_score)) for item in res.results]

    @provider_retry(max_attempts=4, min_wait=1.0, max_wait=16.0)
    async def generate_rag_answer(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str = settings.COHERE_RAG_MODEL,
        temperature: float = 0.2,
    ) -> str:
        response = await self._client.chat(
            model=model,
            max_tokens=settings.LLM_MAX_TOKENS,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        # Cohere v2 ChatResponse returns message.content as a list of content blocks
        parts = [
            block.text
            for block in (response.message.content or [])
            if getattr(block, "text", None)
        ]
        return "\n".join(parts).strip()