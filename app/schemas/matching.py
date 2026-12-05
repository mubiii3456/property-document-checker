"""Pydantic schemas for Matching API (Phase 6)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.flag import FlagSeverity, FlagStatus
from app.models.rule_result import RuleResultStatus


class MatchingRunRequest(BaseModel):
    """Request to run matching for a case."""
    force_rerun: bool = False


class MatchingRunResponse(BaseModel):
    """Response after running matching."""
    case_id: str
    total_rules: int
    passed: int
    failed: int
    not_checked: int
    errors: int
    flags_created: int
    flag_ids: list[str] = Field(default_factory=list)
    message: str


class MatchingSummaryResponse(BaseModel):
    """Matching summary for a case."""
    case_id: str
    total_flags: int
    flags_by_severity: dict[str, int]
    total_rules: int
    rules_by_result: dict[str, int]
    flags: list[dict[str, Any]]
    rule_results: list[dict[str, Any]]


class FlagResponse(BaseModel):
    """Flag response schema."""
    flag_id: str
    case_id: str
    rule_id: str
    severity: FlagSeverity
    title: str
    description: str
    evidence: dict[str, Any]
    confidence: float
    suggested_next_step: str | None
    status: FlagStatus
    user_feedback: str | None
    created_at: datetime
    updated_at: datetime


class FlagListResponse(BaseModel):
    """List of flags with pagination."""
    flags: list[FlagResponse]
    total: int
    skip: int
    limit: int


class RuleResultResponse(BaseModel):
    """Rule result response schema."""
    rule_id: str
    result: RuleResultStatus
    details: str | None
    fields_compared: str | None


class RuleResultListResponse(BaseModel):
    """List of rule results."""
    rule_results: list[RuleResultResponse]
    total: int
