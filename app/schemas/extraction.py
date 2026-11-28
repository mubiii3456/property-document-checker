"""Pydantic schemas for Extraction/OCR."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from app.models.document import DocumentType, DocumentStatus


class OCRPageResult(BaseModel):
    """OCR result for a single page."""
    page_number: int
    text: str
    confidence: float
    language: str
    bounding_boxes: List[Dict[str, Any]]
    preprocessing_metadata: Dict[str, Any]
    ocr_backend: str
    processing_time_seconds: float


class DocumentOCRResult(BaseModel):
    """Complete OCR result for a document."""
    doc_id: str
    pages: List[OCRPageResult]
    total_pages: int
    total_processing_time_seconds: float
    overall_confidence: float
    low_quality_pages: List[int]


class QualityCheckResult(BaseModel):
    """Quality check result for OCR output."""
    overall_confidence: float
    low_quality_pages: List[Dict[str, Any]]
    needs_reupload: bool
    recommendation: str


class ExtractionRequest(BaseModel):
    """Request to start extraction for a document."""
    doc_id: str
    force_reprocess: bool = False


class ExtractionResponse(BaseModel):
    """Response for extraction job."""
    doc_id: str
    status: DocumentStatus
    message: str


class ExtractedField(BaseModel):
    """Single extracted field with metadata."""
    value: Any
    confidence: float
    page: int
    bbox: List[float]  # [x1, y1, x2, y2]


class DocumentExtractedFields(BaseModel):
    """All extracted fields for a document."""
    doc_id: str
    doc_type: DocumentType
    fields: Dict[str, ExtractedField]
    raw_ocr_result: Optional[DocumentOCRResult] = None
    corrected_fields: Dict[str, ExtractedField] = Field(default_factory=dict)


class FieldCorrectionRequest(BaseModel):
    """Request to correct an extracted field."""
    field_name: str
    corrected_value: Any
    confidence: float = 1.0


class FieldCorrectionResponse(BaseModel):
    """Response after field correction."""
    doc_id: str
    field_name: str
    original_value: Any
    corrected_value: Any
    confidence: float