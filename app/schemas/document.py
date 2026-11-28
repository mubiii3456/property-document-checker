"""Pydantic schemas for Document."""
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from app.models.document import DocumentType, DocumentStatus


class DocumentUploadRequest(BaseModel):
    """Schema for document upload request."""
    case_id: str = Field(..., min_length=1, max_length=50)
    doc_type: Optional[DocumentType] = Field(None, description="Document type or auto-detect")


class DocumentResponse(BaseModel):
    """Schema for document response."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    doc_id: str
    case_id: str
    original_filename: str
    mime_type: str
    file_size: int
    doc_type: DocumentType
    page_count: int
    ocr_backend: Optional[str] = None
    status: DocumentStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    """Schema for paginated document list."""
    documents: List[DocumentResponse]
    total: int
    skip: int
    limit: int


class DocumentStatusUpdate(BaseModel):
    """Schema for updating document status."""
    status: DocumentStatus
    error_message: Optional[str] = None
    page_count: Optional[int] = None
    ocr_backend: Optional[str] = None