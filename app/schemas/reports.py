"""Pydantic schemas for Reports API (Phase 7)."""
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field
from enum import Enum


class ReportFormat(str, Enum):
    """Supported report export formats."""
    PDF = "pdf"
    JSON = "json"


class ReportLanguage(str, Enum):
    """Supported report languages."""
    ENGLISH = "en"
    URDU = "ur"


class GenerateReportRequest(BaseModel):
    """Request to generate a report."""
    format: ReportFormat = ReportFormat.PDF
    language: ReportLanguage = ReportLanguage.ENGLISH
    include_evidence: bool = True


class GenerateReportResponse(BaseModel):
    """Response after generating a report."""
    case_id: str
    format: ReportFormat
    language: ReportLanguage
    size_bytes: int
    generated_at: datetime
    download_url: str | None = None
    message: str


class ReportMetadataResponse(BaseModel):
    """Report metadata for a case."""
    case_id: str
    society: str | None
    status: str
    total_flags: int
    flags_by_severity: dict[str, int]
    total_rules: int
    can_generate: bool


class ReportPreviewResponse(BaseModel):
    """Preview of report structure."""
    case_summary: dict[str, Any]
    document_count: int
    flag_count: int
    rule_result_count: int
    extracted_field_count: int
    sections: list[str]