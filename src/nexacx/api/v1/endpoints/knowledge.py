from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.api.v1.deps import get_current_user
from src.nexacx.api.v1.endpoints.auth import get_db
from src.nexacx.api.v1.deps import require_permission , get_qdrant_store
from src.nexacx.db.models.user import User
from src.nexacx.rag.ingest import DocumentIngestionService
from src.nexacx.rag.lifecycle import KnowledgeLifecycleService
from src.nexacx.rag.qdrant_store import QdrantKnowledgeStore
from src.nexacx.rag.retrieve import KnowledgeRetrievalService
from src.nexacx.schemas.knowledge import *
from src.nexacx.services.audit import record_audit


knowledge_router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])

ALLOWED_EXTENSIONS = {"pdf", "docx"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB



def _detect_and_validate_file(file: UploadFile, raw_bytes: bytes) -> str:
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds maximum allowed size of 20 MB.",
        )

    filename = (file.filename or "").lower()
    ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF (.pdf) and DOCX (.docx) files are supported.",
        )
    return ext


def _build_services(
    db: AsyncSession,
    qdrant_store: QdrantKnowledgeStore,
) -> tuple[DocumentIngestionService, KnowledgeLifecycleService, KnowledgeRetrievalService]:
    ingestion = DocumentIngestionService(db=db, qdrant_store=qdrant_store)
    lifecycle = KnowledgeLifecycleService(
        db=db,
        qdrant_store=qdrant_store,
        ingestion_service=ingestion,
    )
    retrieval = KnowledgeRetrievalService(qdrant_store=qdrant_store)
    return ingestion, lifecycle, retrieval


@knowledge_router.post(
    "/upload",
    response_model=IngestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_knowledge_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    category: str = Form(default="general"),
    force_reindex: bool = Form(default=False),
    db: AsyncSession = Depends(get_db),
    qdrant_store: QdrantKnowledgeStore = Depends(get_qdrant_store),
    current_user: User = Depends(require_permission("knowledge:write")),
):
    raw_bytes = await file.read()
    source_type = _detect_and_validate_file(file, raw_bytes)
    doc_title = (title or file.filename or "Untitled Document").rsplit(".", 1)[0]

    ingestion, _, _ = _build_services(db, qdrant_store)
    try:
        result = await ingestion.ingest_document(
            tenant_id=current_user.tenant_id,
            title=doc_title,
            source_type=source_type,
            file_bytes=raw_bytes,
            category=category,
            force_reindex=force_reindex,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="knowledge.document_uploaded", resource_type="knowledge_document",
        resource_id=result.document.id, details={"title": doc_title, "category": category}, request=request)

    return IngestionResponse(
        document=KnowledgeDocumentResponse.model_validate(result.document),
        chunks_indexed=result.chunks_indexed,
        skipped_duplicate=result.skipped_duplicate,
    )


@knowledge_router.get(
    "/",
    response_model=list[KnowledgeDocumentResponse],
)
async def list_knowledge_documents(
    category: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    qdrant_store: QdrantKnowledgeStore = Depends(get_qdrant_store),
    current_user: User = Depends(get_current_user),
):
    _, lifecycle, _ = _build_services(db, qdrant_store)
    docs = await lifecycle.list_tenant_documents(
        tenant_id=current_user.tenant_id,
        category=category,
    )
    return [KnowledgeDocumentResponse.model_validate(d) for d in docs]


@knowledge_router.put(
    "/{document_id}",
    response_model=IngestionResponse,
)
async def update_knowledge_document(
    document_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    category: str | None = Form(default=None),
    force_reindex: bool = Form(default=False),
    db: AsyncSession = Depends(get_db),
    qdrant_store: QdrantKnowledgeStore = Depends(get_qdrant_store),
    current_user: User = Depends(require_permission("knowledge:write")),
):
    raw_bytes = await file.read()
    source_type = _detect_and_validate_file(file, raw_bytes)

    _, lifecycle, _ = _build_services(db, qdrant_store)
    try:
        result = await lifecycle.update_document(
            tenant_id=current_user.tenant_id,
            document_id=document_id,
            file_bytes=raw_bytes,
            source_type=source_type,
            title=title,
            category=category,
            force_reindex=force_reindex,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="knowledge.document_updated", resource_type="knowledge_document",
        resource_id=document_id, details={"title": title, "category": category}, request=request)

    return IngestionResponse(
        document=KnowledgeDocumentResponse.model_validate(result.document),
        chunks_indexed=result.chunks_indexed,
        skipped_duplicate=result.skipped_duplicate,
    )


@knowledge_router.delete(
    "/{document_id}",
    response_model=DeletionResponse,
)
async def delete_knowledge_document(
    document_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    qdrant_store: QdrantKnowledgeStore = Depends(get_qdrant_store),
    current_user: User = Depends(require_permission("knowledge:write")),
):
    _, lifecycle, _ = _build_services(db, qdrant_store)
    result = await lifecycle.delete_document(
        tenant_id=current_user.tenant_id,
        document_id=document_id,
    )
    record_audit(db, tenant_id=current_user.tenant_id, actor_id=current_user.id,
        action="knowledge.document_deleted", resource_type="knowledge_document",
        resource_id=document_id, request=request)
    return DeletionResponse(
        document_id=result.document_id,
        tenant_id=result.tenant_id,
        deleted=result.deleted,
    )


@knowledge_router.post(
    "/query",
    response_model=KnowledgeQueryResponse,
)
async def query_knowledge_base(
    payload: KnowledgeQueryRequest,
    qdrant_store: QdrantKnowledgeStore = Depends(get_qdrant_store),
    current_user: User = Depends(get_current_user),
):
    retrieval = KnowledgeRetrievalService(qdrant_store=qdrant_store)
    try:
        result = await retrieval.retrieve(
            tenant_id=current_user.tenant_id,
            query=payload.query,
            category=payload.category,
            top_n=payload.top_n,
            min_relevance_score=payload.min_relevance_score,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return KnowledgeQueryResponse(
        query=result.query,
        tenant_id=result.tenant_id,
        candidate_count=result.candidate_count,
        citations=[
            CitationResponse(
                index=c.index,
                document_id=c.document_id,
                title=c.title,
                category=c.category,
                section=c.section,
                page_number=c.page_number,
                relevance_score=c.relevance_score,
                snippet=c.snippet,
            )
            for c in result.citations
        ],
        context_block=result.context_block,
    )
