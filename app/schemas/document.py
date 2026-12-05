"""Pydantic schemas for Document."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.document import DocumentStatus, DocumentType


class DocumentUploadRequest(BaseModel):
    """Schema for document upload request."""
    case_id: str = Field(..., min_length=1, max_length=50)
    doc_type: DocumentType | None = Field(None, description="Document type or auto-detect")


class DocumentResponse(BaseModel):
    """Schema for document response."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doc_id: str
    case_id: str
    original_filename: str
    mime_type: str
    file_size: int
    doc_type: DocumentType
    page_count: int
    ocr_backend: str | None = None
    status: DocumentStatus
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    """Schema for paginated document list."""
    documents: list[DocumentResponse]
    total: int
    skip: int
    limit: int


class DocumentStatusUpdate(BaseModel):
    """Schema for updating document status."""
    status: DocumentStatus
    error_message: str | None = None
    page_count: int | None = None
    ocr_backend: str | None = None
