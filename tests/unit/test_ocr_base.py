"""Unit tests for OCR base classes."""
import pytest

from app.services.ocr.base import DocumentOCRResult, OCRBackend, OCRBackendRegistry, OCRResult


class MockOCRBackend(OCRBackend):
    """Mock OCR backend for testing."""

    def __init__(self, name: str, should_fail: bool = False):
        self._name = name
        self._should_fail = should_fail

    @property
    def name(self) -> str:
        return self._name

    async def process_image(self, image, page_number: int) -> OCRResult:
        if self._should_fail:
            raise RuntimeError(f"{self._name} failed")
        return OCRResult(
            text=f"Page {page_number} text from {self._name}",
            confidence=0.9,
            language="en",
            bounding_boxes=[],
            page_number=page_number,
        )

    async def process_pdf(self, pdf_path: str) -> DocumentOCRResult:
        if self._should_fail:
            raise RuntimeError(f"{self._name} failed")
        return DocumentOCRResult(
            doc_id="test-doc",
            pages=[
                OCRResult(
                    text=f"Page 1 from {self._name}",
                    confidence=0.9,
                    language="en",
                    bounding_boxes=[],
                    page_number=1,
                )
            ],
            total_pages=1,
            backend_used=self._name,
            processing_time_seconds=1.0,
        )

    async def health_check(self) -> bool:
        return not self._should_fail


def test_ocr_result_dataclass():
    """Test OCRResult dataclass."""
    result = OCRResult(
        text="Test text",
        confidence=0.95,
        language="en",
        bounding_boxes=[{"text": "Test", "bbox": [0, 0, 100, 20], "confidence": 0.95}],
        page_number=1,
    )
    assert result.text == "Test text"
    assert result.confidence == 0.95
    assert result.page_number == 1


def test_document_ocr_result():
    """Test DocumentOCRResult dataclass."""
    result = DocumentOCRResult(
        doc_id="doc-1",
        pages=[],
        total_pages=0,
        backend_used="test",
        processing_time_seconds=0.5,
    )
    assert result.doc_id == "doc-1"
    assert result.backend_used == "test"


def test_ocr_backend_registry():
    """Test OCRBackendRegistry."""
    registry = OCRBackendRegistry()

    backend1 = MockOCRBackend("primary")
    backend2 = MockOCRBackend("fallback1")
    backend3 = MockOCRBackend("fallback2")

    registry.register(backend1, is_primary=True)
    registry.register(backend2, is_fallback=True)
    registry.register(backend3, is_fallback=True)

    assert registry.get_primary() == backend1
    fallbacks = registry.get_fallbacks()
    assert len(fallbacks) == 2
    assert backend2 in fallbacks
    assert backend3 in fallbacks


@pytest.mark.asyncio
async def test_registry_fallback():
    """Test registry fallback mechanism."""
    registry = OCRBackendRegistry()

    primary = MockOCRBackend("primary", should_fail=True)
    fallback = MockOCRBackend("fallback", should_fail=False)

    registry.register(primary, is_primary=True)
    registry.register(fallback, is_fallback=True)

    # Should fail over to fallback
    result = await registry.process_with_fallback("test.pdf")
    assert result.backend_used == "fallback (fallback from primary)"


@pytest.mark.asyncio
async def test_registry_all_fail():
    """Test registry when all backends fail."""
    registry = OCRBackendRegistry()

    primary = MockOCRBackend("primary", should_fail=True)
    fallback = MockOCRBackend("fallback", should_fail=True)

    registry.register(primary, is_primary=True)
    registry.register(fallback, is_fallback=True)

    with pytest.raises(RuntimeError):
        await registry.process_with_fallback("test.pdf")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
