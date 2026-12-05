"""Pydantic schemas for Knowledge Assistant API (Phase 8)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AskQuestionRequest(BaseModel):
    """Request to ask a question to the knowledge assistant."""
    question: str = Field(..., min_length=1, max_length=2000, description="Question to ask")
    language: str = Field(default="en", pattern="^(en|ur)$", description="Language: en or ur")
    society: str | None = Field(default=None, description="Optional society filter")


class AskQuestionResponse(BaseModel):
    """Response from knowledge assistant."""
    answer: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float
    found: bool
    language: str
    processing_time_ms: float


class ExplainFlagRequest(BaseModel):
    """Request to explain a flag."""
    flag_title: str
    flag_description: str
    language: str = Field(default="en", pattern="^(en|ur)$")


class ExplainFlagResponse(BaseModel):
    """Response for flag explanation."""
    answer: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float
    found: bool
    language: str


class KnowledgeDocumentCreate(BaseModel):
    """Create knowledge document request (admin)."""
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    language: str = Field(default="en", pattern="^(en|ur)$")
    society: str | None = None
    source: str | None = None
    version: str | None = None


class KnowledgeDocumentUpdate(BaseModel):
    """Update knowledge document request (admin)."""
    title: str | None = Field(default=None, max_length=200)
    content: str | None = None
    language: str | None = Field(default=None, pattern="^(en|ur)$")
    society: str | None = None
    source: str | None = None
    version: str | None = None


class KnowledgeDocumentResponse(BaseModel):
    """Knowledge document response."""
    kb_id: str
    title: str
    source: str | None
    language: str
    society: str | None
    version: str | None
    content: str
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    """List of knowledge documents."""
    documents: list[KnowledgeDocumentResponse]
    total: int
    skip: int
    limit: int


class KnowledgeStatsResponse(BaseModel):
    """Knowledge base statistics."""
    total_documents: int
    collection_name: str
    embedding_model: str
    by_language: dict[str, int]
    by_society: dict[str, int]


class ReindexRequest(BaseModel):
    """Request to reindex knowledge base."""
    documents: list[KnowledgeDocumentCreate]


class ReindexResponse(BaseModel):
    """Reindex response."""
    reindexed_count: int
    message: str
