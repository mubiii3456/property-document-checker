"""Document model - uploaded property documents."""
import enum

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class DocumentType(str, enum.Enum):
    """Supported document types."""
    SALE_DEED = "sale_deed"
    FARD = "fard"
    MUTATION = "mutation"
    NOC = "noc"
    UNKNOWN = "unknown"


class DocumentStatus(str, enum.Enum):
    """Document processing status."""
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class Document(BaseModel):
    """Document entity - uploaded file with metadata."""
    __tablename__ = "documents"

    doc_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(50), ForeignKey("cases.case_id"), nullable=False, index=True)
    file_ref: Mapped[str] = mapped_column(String(500), nullable=False)  # Path or object storage key
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    doc_type: Mapped[DocumentType] = mapped_column(String(20), default=DocumentType.UNKNOWN, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ocr_backend: Mapped[str] = mapped_column(String(50), nullable=True)
    status: Mapped[DocumentStatus] = mapped_column(String(20), default=DocumentStatus.QUEUED, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="documents")
    extracted_record: Mapped["ExtractedRecord"] = relationship(
        "ExtractedRecord",
        back_populates="document",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_documents_case_status", "case_id", "status"),
        Index("ix_documents_type", "doc_type"),
    )

    def __repr__(self) -> str:
        return f"<Document(doc_id='{self.doc_id}', type='{self.doc_type}', status='{self.status}')>"
