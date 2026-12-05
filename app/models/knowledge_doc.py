"""KnowledgeDoc model - documents for RAG knowledge base."""
from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class KnowledgeDoc(BaseModel):
    """Knowledge base document for RAG assistant."""
    __tablename__ = "knowledge_docs"

    kb_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[str] = mapped_column(String(500), nullable=True)  # URL or file reference
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")  # en, ur
    society: Mapped[str] = mapped_column(String(100), nullable=True)  # Society-specific or general
    version: Mapped[str] = mapped_column(String(50), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_count: Mapped[int] = mapped_column(default=0, nullable=False)

    __table_args__ = (
        Index("ix_knowledge_docs_language", "language"),
        Index("ix_knowledge_docs_society", "society"),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeDoc(kb_id='{self.kb_id}', title='{self.title}', lang='{self.language}')>"
