"""Unit tests for configuration."""
import pytest

from app.config.settings import DatabaseSettings, OCRSettings, RAGSettings, Settings


def test_database_settings():
    """Test database settings defaults."""
    db = DatabaseSettings()
    assert db.host == "localhost"
    assert db.port == 5432
    assert db.url == "postgresql+asyncpg://postgres:postgres@localhost:5432/pdc"


def test_ocr_settings():
    """Test OCR settings defaults."""
    ocr = OCRSettings()
    assert ocr.primary_backend == "vision_llm"
    assert "paddleocr" in ocr.fallback_backends
    assert "tesseract" in ocr.fallback_backends
    assert ocr.confidence_threshold == 0.75


def test_rag_settings():
    """Test RAG settings defaults."""
    rag = RAGSettings()
    assert rag.embedding_model == "BAAI/bge-m3"
    assert rag.top_k == 5
    assert rag.similarity_threshold == 0.7


def test_main_settings():
    """Test main settings with all nested configs."""
    settings = Settings()
    assert settings.app_name == "Property Document Checker"
    assert settings.api_prefix == "/api/v1"
    assert isinstance(settings.database, DatabaseSettings)
    assert isinstance(settings.ocr, OCRSettings)
    assert isinstance(settings.rag, RAGSettings)
    assert "marla" in settings.unit_conversion
    assert "BR-01" in settings.business_rules
    assert len(settings.business_rules) == 11


def test_business_rules_structure():
    """Test all 11 business rules are configured."""
    settings = Settings()
    rules = settings.business_rules
    expected_rules = [f"BR-{i:02d}" for i in range(1, 12)]
    for rule in expected_rules:
        assert rule in rules
        assert "enabled" in rules[rule]
        assert "severity" in rules[rule]


def test_unit_conversion():
    """Test unit conversion table."""
    settings = Settings()
    conv = settings.unit_conversion
    assert conv["marla"] == 272.25
    assert conv["kanal"] == 5445.0
    assert conv["sqft"] == 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
