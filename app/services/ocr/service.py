"""OCR Service - orchestrates OCR processing with fallback."""
import logging
from pathlib import Path

from app.config.settings import settings
from app.services.ocr.base import DocumentOCRResult, ocr_registry

logger = logging.getLogger(__name__)


class OCRService:
    """High-level OCR service with preprocessing and fallback."""

    def __init__(self):
        self.registry = ocr_registry

    async def process_document(self, file_path: str) -> DocumentOCRResult:
        """Process a document with the configured OCR pipeline."""
        path = Path(file_path)

        # Validate file
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in settings.storage.allowed_extensions:
            raise ValueError(f"Unsupported file type: {suffix}")

        # Process with fallback
        logger.info(f"Processing {file_path} with OCR...")
        result = await self.registry.process_with_fallback(file_path)
        logger.info(f"OCR completed using {result.backend_used} in {result.processing_time_seconds:.2f}s")

        return result

    async def check_quality(self, result: DocumentOCRResult) -> dict:
        """Check OCR quality and flag low-quality pages."""
        low_quality_pages = []
        for page in result.pages:
            if page.confidence < settings.ocr.confidence_threshold:
                low_quality_pages.append({
                    "page": page.page_number,
                    "confidence": page.confidence,
                    "text_length": len(page.text),
                })

        return {
            "overall_confidence": sum(p.confidence for p in result.pages) / len(result.pages) if result.pages else 0,
            "low_quality_pages": low_quality_pages,
            "needs_reupload": len(low_quality_pages) > 0,
        }


# Global service instance
ocr_service = OCRService()
