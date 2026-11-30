from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.db.models.knowledge import KnowledgeDocument
from src.nexacx.rag.ingest import DocumentIngestionService, IngestionResult
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore


@dataclass
class DeletionResult:
    document_id: UUID
    tenant_id: UUID
    deleted: bool


class KnowledgeLifecycleService:
    def __init__(
        self,
        *,
        db: AsyncSession,
        qdrant_store: QdrantKnowledgeStore,
        ingestion_service: DocumentIngestionService,
    ) -> None:
        self.db = db
        self.qdrant_store = qdrant_store
        self.ingestion_service = ingestion_service

    async def get_tenant_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> KnowledgeDocument:
        stmt = select(KnowledgeDocument).where(
            and_(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.tenant_id == tenant_id,
            )
        )
        doc = (await self.db.execute(stmt)).scalar_one_or_none()
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge document not found for this tenant.",
            )
        return doc

    async def list_tenant_documents(
        self,
        *,
        tenant_id: UUID,
        category: str | None = None,
    ) -> list[KnowledgeDocument]:
        conditions = [KnowledgeDocument.tenant_id == tenant_id]
        if category:
            conditions.append(KnowledgeDocument.category == category)

        stmt = (
            select(KnowledgeDocument)
            .where(and_(*conditions))
            .order_by(KnowledgeDocument.updated_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
        file_bytes: bytes,
        source_type: str,
        title: str | None = None,
        category: str | None = None,
        force_reindex: bool = False,
    ) -> IngestionResult:
        existing = await self.get_tenant_document(
            tenant_id=tenant_id,
            document_id=document_id,
        )

        target_title = (title or existing.title).strip()
        target_category = category or existing.category

        # If renaming the document title, update it before re-ingesting so (tenant_id, title) matches
        if target_title != existing.title:
            existing.title = target_title
            await self.db.commit()
            await self.db.refresh(existing)

        return await self.ingestion_service.ingest_document(
            tenant_id=tenant_id,
            title=target_title,
            source_type=source_type,
            file_bytes=file_bytes,
            category=target_category,
            force_reindex=force_reindex,
        )

    async def delete_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> DeletionResult:
        # 1. Verify existence & tenant ownership in PostgreSQL
        await self.get_tenant_document(
            tenant_id=tenant_id,
            document_id=document_id,
        )

        # 2. Remove all Qdrant vectors for this tenant + document first
        await self.qdrant_store.delete_by_document(
            tenant_id=str(tenant_id),
            document_id=str(document_id),
        )

        # 3. Remove metadata row scoped strictly by both id and tenant_id
        stmt = delete(KnowledgeDocument).where(
            and_(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.tenant_id == tenant_id,
            )
        )
        await self.db.execute(stmt)
        await self.db.commit()

        return DeletionResult(
            document_id=document_id,
            tenant_id=tenant_id,
            deleted=True,
        )