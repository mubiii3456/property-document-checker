"""Case model - groups documents for a single property."""
import enum

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class CaseStatus(str, enum.Enum):
    """Case processing status."""
    DRAFT = "draft"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DELETED = "deleted"


class Case(BaseModel):
    """Case entity - groups documents of one property."""
    __tablename__ = "cases"

    case_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    society: Mapped[str] = mapped_column(String(100), nullable=True)
    status: Mapped[CaseStatus] = mapped_column(
        String(20),
        default=CaseStatus.DRAFT,
        nullable=False,
    )
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # Relationships
    documents: Mapped[list["Document"]] = relationship(
        "Document",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    flags: Mapped[list["Flag"]] = relationship(
        "Flag",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    rule_results: Mapped[list["RuleResult"]] = relationship(
        "RuleResult",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_cases_status_created", "status", "created_at"),
        Index("ix_cases_society", "society"),
    )

    def __repr__(self) -> str:
        return f"<Case(case_id='{self.case_id}', status='{self.status}')>"
