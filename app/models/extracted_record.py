"""ExtractedRecord model - structured fields extracted from documents."""
from typing import Dict, Any
from sqlalchemy import String, ForeignKey, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel


class ExtractedRecord(BaseModel):
    """Extracted fields from a document with confidence scores."""
    __tablename__ = "extracted_records"

    record_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    doc_id: Mapped[str] = mapped_column(String(50), ForeignKey("documents.doc_id"), nullable=False, index=True)

    # JSON fields storing {value, confidence, page, bbox} per field
    fields: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    confidences: Mapped[Dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    corrected_fields: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="extracted_record")

    __table_args__ = (
        Index("ix_extracted_records_doc", "doc_id"),
    )

    def __repr__(self) -> str:
        return f"<ExtractedRecord(record_id='{self.record_id}', fields={len(self.fields)})>"

    def get_field_value(self, field_name: str) -> Any:
        """Get field value, preferring corrected over original."""
        if field_name in self.corrected_fields:
            return self.corrected_fields[field_name].get("value")
        return self.fields.get(field_name, {}).get("value")

    def get_field_confidence(self, field_name: str) -> float:
        """Get field confidence score."""
        if field_name in self.corrected_fields:
            return self.corrected_fields[field_name].get("confidence", 1.0)
        return self.confidences.get(field_name, 0.0)

    def set_correction(self, field_name: str, value: Any, confidence: float = 1.0) -> None:
        """Set a corrected value for a field."""
        self.corrected_fields[field_name] = {
            "value": value,
            "confidence": confidence,
            "corrected_at": __import__("datetime").datetime.utcnow().isoformat(),
        }