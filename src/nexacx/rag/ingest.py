from dataclasses import dataclass
import hashlib
from typing import Any
from uuid import NAMESPACE_DNS, UUID, uuid5

from qdrant_client import models
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models import KnowledgeDocument
from src.nexacx.rag.chunker import DocumentChunk, chunk_extracted_sections
from src.nexacx.rag.cohere_client import CohereRAGClient
from src.nexacx.rag.extractor import extract_document_sections
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore


@dataclass
class IngestionResult:
    document: KnowledgeDocument
    chunks_indexed: int
    skipped_duplicate: bool


def _compute_sha256(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def _build_chunk_point_id(
    *,
    tenant_id: UUID,
    document_id: UUID,
    version: int,
    chunk_index: int,
) -> str:
    # Deterministic UUID per (tenant, document, version, chunk) so re-runs are idempotent
    name = f"{tenant_id}:{document_id}:v{version}:c{chunk_index}"
    return str(uuid5(NAMESPACE_DNS, name))


def _to_qdrant_points(
    *,
    chunks: list[DocumentChunk],
    dense_vectors: list[list[float]],
    tenant_id: UUID,
    document_id: UUID,
    title: str,
    category: str,
    source_type: str,
    version: int,
    sparse_model: str,
) -> list[models.PointStruct]:
    if len(chunks) != len(dense_vectors):
        raise ValueError(
            f"Chunk count ({len(chunks)}) does not match embedding count ({len(dense_vectors)})."
        )

    tenant_str = str(tenant_id)
    doc_str = str(document_id)
    points: list[models.PointStruct] = []

    for chunk, dense_vec in zip(chunks, dense_vectors):
        point_id = _build_chunk_point_id(
            tenant_id=tenant_id,
            document_id=document_id,
            version=version,
            chunk_index=chunk.chunk_index,
        )
        payload: dict[str, Any] = {
            "tenant_id": tenant_str,
            "document_id": doc_str,
            "title": title,
            "category": category,
            "source_type": source_type,
            "version": version,
            "chunk_index": chunk.chunk_index,
            "section": chunk.section,
            "page_number": chunk.page_number,
            "text": chunk.text,
            "embedded_text": chunk.embedded_text,
        }
        points.append(
            models.PointStruct(
                id=point_id,
                vector={
                    "dense": dense_vec,
                    "sparse": models.Document(
                        text=chunk.embedded_text,
                        model=sparse_model,
                    ),
                },
                payload=payload,
            )
        )

    return points


class DocumentIngestionService:
    def __init__(
        self,
        *,
        db: AsyncSession,
        qdrant_store: QdrantKnowledgeStore,
        cohere_api_key: str | None = None,
        max_chunk_chars: int = 900,
        chunk_overlap_chars: int = 120,
    ) -> None:
        self.db = db
        self.qdrant_store = qdrant_store
        self.cohere_api_key = cohere_api_key
        self.max_chunk_chars = max_chunk_chars
        self.chunk_overlap_chars = chunk_overlap_chars

    async def _get_existing_document(
        self,
        *,
        tenant_id: UUID,
        title: str,
    ) -> KnowledgeDocument | None:
        stmt = select(KnowledgeDocument).where(
            and_(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.title == title,
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def ingest_document(
        self,
        *,
        tenant_id: UUID,
        title: str,
        source_type: str,
        file_bytes: bytes,
        category: str = "general",
        force_reindex: bool = False,
    ) -> IngestionResult:
        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("Document title cannot be empty.")

        normalized_source = source_type.lower().lstrip(".")
        file_hash = _compute_sha256(file_bytes)

        existing = await self._get_existing_document(
            tenant_id=tenant_id,
            title=normalized_title,
        )

        # 1. Idempotent skip when content hash is unchanged and already indexed
        if (
            existing is not None
            and not force_reindex
            and existing.sha256_hash == file_hash
            and existing.status == "indexed"
        ):
            return IngestionResult(
                document=existing,
                chunks_indexed=existing.chunk_count,
                skipped_duplicate=True,
            )

        # 2. Create or bump version in Postgres with status="processing"
        if existing is None:
            doc = KnowledgeDocument(
                tenant_id=tenant_id,
                title=normalized_title,
                category=category,
                source_type=normalized_source,
                sha256_hash=file_hash,
                version=1,
                chunk_count=0,
                status="processing",
                error_message=None,
            )
            self.db.add(doc)
        else:
            doc = existing
            doc.category = category
            doc.source_type = normalized_source
            doc.sha256_hash = file_hash
            doc.version = existing.version + 1
            doc.status = "processing"
            doc.error_message = None

        await self.db.commit()
        await self.db.refresh(doc)

        try:
            # 3. Extract structure & build heading-aware chunks
            sections = extract_document_sections(
                file_bytes=file_bytes,
                source_type=normalized_source,
                title=normalized_title,
            )
            chunks = chunk_extracted_sections(
                sections,
                document_title=normalized_title,
                category=category,
                max_chars=self.max_chunk_chars,
                overlap_chars=self.chunk_overlap_chars,
            )
            if not chunks:
                raise ValueError(f"No chunks generated from '{normalized_title}'.")

            # 4. Generate tenant-scoped embeddings via Cohere
            rag_client = CohereRAGClient(
                # tenant_id=str(tenant_id),
                api_key=self.cohere_api_key,
            )
            dense_vectors = await rag_client.embed_documents(
                # tenant_id=str(tenant_id),
                texts=[c.embedded_text for c in chunks],
            )

            # 5. Upsert new version points into Qdrant, then prune older versions
            await self.qdrant_store.ensure_collection()
            points = _to_qdrant_points(
                chunks=chunks,
                dense_vectors=dense_vectors,
                tenant_id=tenant_id,
                document_id=doc.id,
                title=normalized_title,
                category=category,
                source_type=normalized_source,
                version=doc.version,
                sparse_model=self.qdrant_store.SPARSE_MODEL,
            )
            await self.qdrant_store.upsert_chunks(points)

            if doc.version > 1:
                await self.qdrant_store.delete_by_document(
                    tenant_id=str(tenant_id),
                    document_id=str(doc.id),
                    max_version_exclusive=doc.version,
                )

            # 6. Mark indexed in PostgreSQL
            doc.chunk_count = len(chunks)
            doc.status = "indexed"
            doc.error_message = None
            await self.db.commit()
            await self.db.refresh(doc)

            return IngestionResult(
                document=doc,
                chunks_indexed=len(chunks),
                skipped_duplicate=False,
            )

        except Exception as exc:
            await self.db.rollback()
            # Re-fetch or update status to "failed" so operators see what broke
            failed_doc = await self._get_existing_document(
                tenant_id=tenant_id,
                title=normalized_title,
            )
            if failed_doc is not None:
                failed_doc.status = "failed"
                failed_doc.error_message = str(exc)[:1000]
                await self.db.commit()
                await self.db.refresh(failed_doc)
            raise