"""Pydantic schemas for Case."""
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from app.models.case import CaseStatus


class CaseBase(BaseModel):
    """Base case schema."""
    case_id: str = Field(..., min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")
    society: Optional[str] = Field(None, max_length=100)


class CaseCreate(CaseBase):
    """Schema for creating a case."""
    pass


class CaseUpdate(BaseModel):
    """Schema for updating a case."""
    society: Optional[str] = Field(None, max_length=100)
    status: Optional[CaseStatus] = None


class CaseResponse(CaseBase):
    """Schema for case response."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: CaseStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CaseListResponse(BaseModel):
    """Schema for paginated case list."""
    cases: List[CaseResponse]
    total: int
    skip: int
    limit: int