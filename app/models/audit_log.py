"""AuditLog model - processing audit trail without document content."""
from typing import Dict, Any
from sqlalchemy import String, Text, ForeignKey, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import BaseModel


class AuditLog(BaseModel):
    """Audit log - metadata only, no document content."""
    __tablename__ = "audit_logs"

    log_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)  # upload, extract, match, report, delete
    case_id: Mapped[str] = mapped_column(String(50), ForeignKey("cases.case_id"), nullable=True, index=True)
    user_id: Mapped[str] = mapped_column(String(50), nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(500), nullable=True)

    __table_args__ = (
        Index("ix_audit_logs_case", "case_id"),
        Index("ix_audit_logs_action", "action"),
        Index("ix_audit_logs_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AuditLog(log_id='{self.log_id}', action='{self.action}', case='{self.case_id}')>"