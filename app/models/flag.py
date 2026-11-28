"""Flag model - red flags from cross-document matching."""
import enum
from typing import Dict, Any
from sqlalchemy import String, Text, ForeignKey, JSON, Float, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel


class FlagSeverity(str, enum.Enum):
    """Flag severity levels."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FlagStatus(str, enum.Enum):
    """Flag resolution status."""
    OPEN = "open"
    REVIEWED = "reviewed"
    RESOLVED = "resolved"
    FALSE_POSITIVE = "false_positive"


class Flag(BaseModel):
    """Flag entity - detected inconsistency or risk."""
    __tablename__ = "flags"

    flag_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(50), ForeignKey("cases.case_id"), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # e.g., BR-01, BR-02
    severity: Mapped[FlagSeverity] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    suggested_next_step: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[FlagStatus] = mapped_column(String(20), default=FlagStatus.OPEN, nullable=False)
    user_feedback: Mapped[str] = mapped_column(String(20), nullable=True)  # useful/not_useful/wrong

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="flags")

    __table_args__ = (
        Index("ix_flags_case_severity", "case_id", "severity"),
        Index("ix_flags_rule", "rule_id"),
        Index("ix_flags_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Flag(flag_id='{self.flag_id}', rule='{self.rule_id}', severity='{self.severity}')>"