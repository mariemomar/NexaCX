from dataclasses import dataclass
from typing import Any
from qdrant_client import AsyncQdrantClient, models
from src.nexacx.config import settings


@dataclass
class RetrievedChunk:
    point_id: str
    score: float
    text: str
    document_id: str
    title: str
    category: str
    section: str | None
    page_number: int | None
    chunk_index: int
    version: int


class QdrantKnowledgeStore:
    SPARSE_MODEL = "Qdrant/bm25"

    def __init__(
        self,
        url: str = settings.QDRANT_HOST,
        api_key: str | None = None,
        collection_name: str = "nexacx_knowledge_base",
        dense_dim: int = 1024,
    ) -> None:
        self.collection_name = collection_name
        self.dense_dim = dense_dim
        self.client = AsyncQdrantClient(url=url, api_key=api_key)

    async def ensure_collection(self) -> None:
        exists = await self.client.collection_exists(self.collection_name)
        if not exists:
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config={
                    "dense": models.VectorParams(
                        size=self.dense_dim,
                        distance=models.Distance.COSINE,
                    )
                },
                sparse_vectors_config={ # sparse is searching relying on the keyword not semantic search
                    "sparse": models.SparseVectorParams(
                        modifier=models.Modifier.IDF,
                    )
                },
            )

        # Ensure tenant, document, and category payload indexes exist
        for field_name in ("tenant_id", "document_id", "category"):
            await self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name=field_name,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )

    @staticmethod
    def _tenant_filter(
        tenant_id: str,
        category: str | None = None,
        document_ids: list[str] | None = None,
    ) -> models.Filter:
        must: list[models.Condition] = [
            models.FieldCondition(
                key="tenant_id",
                match=models.MatchValue(value=str(tenant_id)),
            )
        ]
        if category:
            must.append(
                models.FieldCondition(
                    key="category",
                    match=models.MatchValue(value=category),
                )
            )
        if document_ids:
            must.append(
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchAny(any=[str(d) for d in document_ids]),
                )
            )
        return models.Filter(must=must)

    async def upsert_chunks(self, points: list[models.PointStruct]) -> None:
        if not points:
            return
        await self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

    async def delete_by_document(
        self,
        tenant_id: str,
        document_id: str,
        max_version_exclusive: int | None = None,
    ) -> None:
        must: list[models.Condition] = [
            models.FieldCondition(
                key="tenant_id",
                match=models.MatchValue(value=str(tenant_id)),
            ),
            models.FieldCondition(
                key="document_id",
                match=models.MatchValue(value=str(document_id)),
            ),
        ]
        if max_version_exclusive is not None:
            must.append(
                models.FieldCondition(
                    key="version",
                    range=models.Range(lt=max_version_exclusive),
                )
            )
        await self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(filter=models.Filter(must=must)),
            wait=True,
        )

    async def hybrid_search(
        self,
        *,
        tenant_id: str,
        query_text: str,
        query_dense_vector: list[float],
        prefetch_limit: int = 20,
        limit: int = 20,
        category: str | None = None,
        document_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        q_filter = self._tenant_filter(
            tenant_id=tenant_id,
            category=category,
            document_ids=document_ids,
        )

        response = await self.client.query_points(
            collection_name=self.collection_name,
            prefetch=[
                models.Prefetch(
                    query=query_dense_vector,
                    using="dense",
                    filter=q_filter,
                    limit=prefetch_limit,
                ),
                models.Prefetch(
                    query=models.Document(text=query_text, model=self.SPARSE_MODEL),
                    using="sparse",
                    filter=q_filter,
                    limit=prefetch_limit,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            query_filter=q_filter,
            with_payload=True,
            limit=limit,
        )

        chunks: list[RetrievedChunk] = []
        for pt in response.points:
            payload: dict[str, Any] = pt.payload or {}
            chunks.append(
                RetrievedChunk(
                    point_id=str(pt.id),
                    score=float(pt.score or 0.0),
                    text=str(payload.get("text", "")),
                    document_id=str(payload.get("document_id", "")),
                    title=str(payload.get("title", "")),
                    category=str(payload.get("category", "")),
                    section=payload.get("section"),
                    page_number=payload.get("page_number"),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    version=int(payload.get("version", 1)),
                )
            )
        return chunks