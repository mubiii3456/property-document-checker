"""Pydantic schemas for Case."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.case import CaseStatus


class CaseBase(BaseModel):
    """Base case schema."""
    case_id: str = Field(..., min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")
    society: str | None = Field(None, max_length=100)


class CaseCreate(CaseBase):
    """Schema for creating a case."""
    pass


class CaseUpdate(BaseModel):
    """Schema for updating a case."""
    society: str | None = Field(None, max_length=100)
    status: CaseStatus | None = None


class CaseResponse(CaseBase):
    """Schema for case response."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: CaseStatus
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class CaseListResponse(BaseModel):
    """Schema for paginated case list."""
    cases: list[CaseResponse]
    total: int
    skip: int
    limit: int
