"""Base OCR backend interface - pluggable architecture (FR-OC-5)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from PIL import Image


@dataclass
class OCRResult:
    """Result from OCR processing."""
    text: str
    confidence: float
    language: str
    bounding_boxes: list[dict]  # [{"text": "...", "bbox": [x1,y1,x2,y2], "confidence": 0.9}, ...]
    page_number: int


@dataclass
class DocumentOCRResult:
    """Complete OCR result for a document."""
    doc_id: str
    pages: list[OCRResult]
    total_pages: int
    backend_used: str
    processing_time_seconds: float


class OCRBackend(ABC):
    """Abstract base class for OCR backends."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Backend identifier."""
        pass

    @abstractmethod
    async def process_image(self, image: Image.Image, page_number: int) -> OCRResult:
        """Process a single image/page."""
        pass

    @abstractmethod
    async def process_pdf(self, pdf_path: str) -> DocumentOCRResult:
        """Process a multi-page PDF."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if backend is available."""
        pass


class OCRBackendRegistry:
    """Registry for managing OCR backends."""

    def __init__(self):
        self._backends: dict[str, OCRBackend] = {}
        self._primary: str | None = None
        self._fallbacks: list[str] = []

    def register(self, backend: OCRBackend, is_primary: bool = False, is_fallback: bool = False):
        """Register an OCR backend."""
        self._backends[backend.name] = backend
        if is_primary:
            self._primary = backend.name
        if is_fallback:
            self._fallbacks.append(backend.name)

    def get_primary(self) -> OCRBackend | None:
        """Get primary backend."""
        if self._primary and self._primary in self._backends:
            return self._backends[self._primary]
        return None

    def get_fallbacks(self) -> list[OCRBackend]:
        """Get fallback backends in order."""
        return [self._backends[name] for name in self._fallbacks if name in self._backends]

    def get_all(self) -> list[OCRBackend]:
        """Get all registered backends."""
        return list(self._backends.values())

    async def process_with_fallback(self, pdf_path: str) -> DocumentOCRResult:
        """Process with primary, fallback to others on failure."""
        primary = self.get_primary()
        if not primary:
            raise RuntimeError("No primary OCR backend configured")

        try:
            return await primary.process_pdf(pdf_path)
        except Exception as e:
            # Try fallbacks
            for fallback in self.get_fallbacks():
                try:
                    result = await fallback.process_pdf(pdf_path)
                    result.backend_used = f"{fallback.name} (fallback from {primary.name})"
                    return result
                except Exception:
                    continue
            # If all fail, raise original error
            raise e


# Global registry instance
ocr_registry = OCRBackendRegistry()
