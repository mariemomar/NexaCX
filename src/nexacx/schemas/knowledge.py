from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime


class KnowledgeDocumentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    title: str
    category: str
    source_type: str
    version: int
    chunk_count: int
    status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IngestionResponse(BaseModel):
    document: KnowledgeDocumentResponse
    chunks_indexed: int
    skipped_duplicate: bool


class DeletionResponse(BaseModel):
    document_id: UUID
    tenant_id: UUID
    deleted: bool


class KnowledgeQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    category: str | None = None
    top_n: int = Field(default=5, ge=1, le=15)
    min_relevance_score: float = Field(default=0.2, ge=0.0, le=1.0)


class CitationResponse(BaseModel):
    index: int
    document_id: str
    title: str
    category: str
    section: str | None = None
    page_number: int | None = None
    relevance_score: float
    snippet: str


class KnowledgeQueryResponse(BaseModel):
    query: str
    tenant_id: str
    candidate_count: int
    citations: list[CitationResponse]
    context_block: str

