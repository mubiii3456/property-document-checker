"""Pydantic schemas for Admin API (Phase 9)."""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ConfigSection(str, Enum):
    """Configuration sections that can be updated."""
    MATCHING = "matching"
    OCR = "ocr"
    RAG = "rag"
    STORAGE = "storage"
    SECURITY = "security"
    UNIT_CONVERSION = "unit_conversion"
    FLAG_SEVERITY = "flag_severity"
    BUSINESS_RULES = "business_rules"


class MatchingConfigUpdate(BaseModel):
    """Matching configuration update."""
    name_fuzzy_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    area_tolerance_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    encumbrance_check_enabled: bool | None = None
    date_order_check_enabled: bool | None = None


class OCRConfigUpdate(BaseModel):
    """OCR configuration update."""
    primary_backend: str | None = Field(default=None, pattern="^(vision_llm|paddleocr|tesseract)$")
    fallback_backends: list[str] | None = None
    vision_llm_model: str | None = None
    paddleocr_lang: list[str] | None = None
    tesseract_lang: str | None = None
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class RAGConfigUpdate(BaseModel):
    """RAG configuration update."""
    embedding_model: str | None = None
    embedding_device: str | None = Field(default=None, pattern="^(cpu|cuda)$")
    top_k: int | None = Field(default=None, ge=1, le=50)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    llm_model: str | None = None


class StorageConfigUpdate(BaseModel):
    """Storage configuration update."""
    max_file_size_mb: int | None = Field(default=None, ge=1, le=100)
    max_files_per_case: int | None = Field(default=None, ge=1, le=50)
    allowed_extensions: list[str] | None = None
    encrypt_at_rest: bool | None = None
    delete_after_session: bool | None = None
    session_timeout_hours: int | None = Field(default=None, ge=1, le=168)


class SecurityConfigUpdate(BaseModel):
    """Security configuration update."""
    algorithm: str | None = None
    access_token_expire_minutes: int | None = Field(default=None, ge=5, le=1440)
    cnic_mask_digits: int | None = Field(default=None, ge=1, le=12)


class UnitConversionUpdate(BaseModel):
    """Unit conversion table update."""
    units: dict[str, float] = Field(..., description="Unit name to square feet conversion")


class FlagSeverityUpdate(BaseModel):
    """Flag severity configuration update."""
    severities: dict[str, dict[str, Any]] = Field(..., description="Severity configurations")


class BusinessRuleUpdate(BaseModel):
    """Business rule configuration update."""
    rule_id: str = Field(..., pattern="^BR-\\d{2}$")
    enabled: bool | None = None
    severity: str | None = Field(default=None, pattern="^(high|medium|low)$")
    fuzzy_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    tolerance: float | None = Field(default=None, ge=0.0, le=100.0)
    months: int | None = Field(default=None, ge=1, le=60)
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class ConfigUpdateRequest(BaseModel):
    """Configuration update request."""
    section: ConfigSection
    data: dict[str, Any]


class ConfigResponse(BaseModel):
    """Current configuration response."""
    matching: dict[str, Any]
    ocr: dict[str, Any]
    rag: dict[str, Any]
    storage: dict[str, Any]
    security: dict[str, Any]
    unit_conversion: dict[str, float]
    flag_severity: dict[str, dict[str, Any]]
    business_rules: dict[str, dict[str, Any]]


class AuditLogFilter(BaseModel):
    """Audit log filter parameters."""
    action: str | None = None
    case_id: str | None = None
    user_id: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=100)


class AuditLogResponse(BaseModel):
    """Audit log response."""
    log_id: str
    action: str
    case_id: str | None
    user_id: str | None
    details: dict[str, Any]
    ip_address: str | None
    user_agent: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """Paginated audit log list."""
    logs: list[AuditLogResponse]
    total: int
    skip: int
    limit: int


class FlagFeedbackRequest(BaseModel):
    """User feedback on a flag (FR-AD-3)."""
    feedback: str = Field(..., pattern="^(useful|not_useful|wrong)$")


class FlagFeedbackResponse(BaseModel):
    """Flag feedback response."""
    flag_id: str
    feedback: str
    updated_at: datetime


class SystemStatsResponse(BaseModel):
    """System statistics for admin dashboard."""
    total_cases: int
    total_documents: int
    total_flags: int
    flags_by_severity: dict[str, int]
    total_rules_evaluated: int
    rules_by_result: dict[str, int]
    total_knowledge_docs: int
    storage_used_mb: float
    avg_processing_time_ms: float
