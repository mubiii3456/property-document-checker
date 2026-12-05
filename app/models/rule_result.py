"""RuleResult model - result of each matching rule execution."""
import enum

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class RuleResultStatus(str, enum.Enum):
    """Rule execution result."""
    PASS = "pass"
    FAIL = "fail"
    NOT_CHECKED = "not_checked"
    ERROR = "error"


class RuleResult(BaseModel):
    """RuleResult entity - result of applying a business rule."""
    __tablename__ = "rule_results"

    case_id: Mapped[str] = mapped_column(String(50), ForeignKey("cases.case_id"), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    result: Mapped[RuleResultStatus] = mapped_column(String(20), nullable=False)
    details: Mapped[str] = mapped_column(String(500), nullable=True)
    fields_compared: Mapped[list[str]] = mapped_column(String(500), nullable=True)  # JSON array as string

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="rule_results")

    __table_args__ = (
        Index("ix_rule_results_case_rule", "case_id", "rule_id", unique=True),
        Index("ix_rule_results_result", "result"),
    )

    def __repr__(self) -> str:
        return f"<RuleResult(case='{self.case_id}', rule='{self.rule_id}', result='{self.result}')>"
