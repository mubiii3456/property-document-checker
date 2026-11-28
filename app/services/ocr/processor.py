"""OCR Processor - orchestrates preprocessing + OCR backends."""
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict

from app.services.ocr.base import ocr_registry, OCRResult, DocumentOCRResult
from app.services.preprocessing.image_processing import (
    ImagePreprocessor, split_pdf_pages, get_pdf_page_count, preprocessor
)
from app.config.settings import settings
from app.core.logging import logger


@dataclass
class PageOCRResult:
    """OCR result for a single page with preprocessing metadata."""
    page_number: int
    text: str
    confidence: float
    language: str
    bounding_boxes: List[Dict[str, Any]]
    preprocessing_metadata: Dict[str, Any]
    ocr_backend: str
    processing_time_seconds: float


@dataclass
class DocumentOCRResult:
    """Complete OCR result for a document."""
    doc_id: str
    pages: List[PageOCRResult]
    total_pages: int
    total_processing_time_seconds: float
    overall_confidence: float
    low_quality_pages: List[int]


class OCRProcessor:
    """High-level OCR processor with preprocessing and quality checks."""

    def __init__(self):
        self.registry = ocr_registry
        self.preprocessor = preprocessor

    async def process_document(self, file_path: str, doc_id: str) -> DocumentOCRResult:
        """
        Process a document through the full OCR pipeline.

        FR-OC-1: Split multi-page PDFs into pages
        FR-OC-2: Deskew and denoise photographed pages
        FR-OC-3: Extract Urdu and English text (mixed-script)
        FR-OC-4: Record page number and bounding box for every value
        FR-OC-5: Pluggable OCR backend (via registry)
        FR-OC-6: Flag low-quality pages
        """
        start_time = time.time()
        path = Path(file_path)

        # Validate file
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in settings.storage.allowed_extensions:
            raise ValueError(f"Unsupported file type: {suffix}")

        # Get primary backend
        primary_backend = self.registry.get_primary()
        if not primary_backend:
            raise RuntimeError("No primary OCR backend configured")

        # Split PDF into pages (FR-OC-1)
        if suffix == '.pdf':
            page_images = split_pdf_pages(file_path)
        else:
            # Single image
            from PIL import Image
            page_images = [Image.open(file_path)]

        total_pages = len(page_images)
        logger.info(f"Processing {total_pages} page(s) for doc {doc_id}")

        # Process each page
        page_results = []
        for i, page_image in enumerate(page_images):
            page_num = i + 1
            page_result = await self._process_page(
                page_image, page_num, primary_backend, doc_id
            )
            page_results.append(page_result)

        # Calculate overall confidence
        overall_confidence = (
            sum(p.confidence for p in page_results) / len(page_results)
            if page_results else 0.0
        )

        # Identify low-quality pages (FR-OC-6)
        low_quality_pages = [
            p.page_number for p in page_results
            if p.confidence < settings.ocr.confidence_threshold
        ]

        total_time = time.time() - start_time

        result = DocumentOCRResult(
            doc_id=doc_id,
            pages=page_results,
            total_pages=total_pages,
            total_processing_time_seconds=total_time,
            overall_confidence=overall_confidence,
            low_quality_pages=low_quality_pages,
        )

        logger.info(
            f"OCR completed for {doc_id}: {total_pages} pages, "
            f"confidence={overall_confidence:.2f}, time={total_time:.2f}s"
        )

        if low_quality_pages:
            logger.warning(f"Low quality pages detected: {low_quality_pages}")

        return result

    async def _process_page(
        self,
        page_image,
        page_number: int,
        backend,
        doc_id: str,
    ) -> PageOCRResult:
        """Process a single page through preprocessing + OCR."""
        page_start = time.time()

        # Preprocess (FR-OC-2: deskew, denoise)
        processed_image, prep_metadata = self.preprocessor.preprocess(page_image)

        # Run OCR (FR-OC-3: Urdu+English, FR-OC-4: bounding boxes)
        ocr_result = await backend.process_image(processed_image, page_number)

        # Calculate processing time
        processing_time = time.time() - page_start

        return PageOCRResult(
            page_number=page_number,
            text=ocr_result.text,
            confidence=ocr_result.confidence,
            language=ocr_result.language,
            bounding_boxes=ocr_result.bounding_boxes,
            preprocessing_metadata=prep_metadata,
            ocr_backend=backend.name,
            processing_time_seconds=processing_time,
        )

    def check_quality(self, result: DocumentOCRResult) -> Dict[str, Any]:
        """
        Check OCR quality and determine if re-upload needed.

        FR-OC-6: Flag pages with unreadable/low-quality content and ask for better upload.
        """
        low_quality = []
        for page in result.pages:
            if page.confidence < settings.ocr.confidence_threshold:
                low_quality.append({
                    "page": page.page_number,
                    "confidence": page.confidence,
                    "text_length": len(page.text),
                    "preprocessing": page.preprocessing_metadata,
                })

        needs_reupload = len(low_quality) > 0

        return {
            "overall_confidence": result.overall_confidence,
            "low_quality_pages": low_quality,
            "needs_reupload": needs_reupload,
            "recommendation": (
                "Please upload clearer images for flagged pages"
                if needs_reupload else "Quality acceptable"
            ),
        }

    async def process_with_fallback(self, file_path: str, doc_id: str) -> DocumentOCRResult:
        """Process with fallback backends if primary fails."""
        primary = self.registry.get_primary()
        if not primary:
            raise RuntimeError("No primary OCR backend configured")

        try:
            return await self.process_document(file_path, doc_id)
        except Exception as e:
            logger.warning(f"Primary OCR ({primary.name}) failed: {e}. Trying fallbacks...")

            for fallback in self.registry.get_fallbacks():
                try:
                    # Temporarily swap primary
                    original_primary = self.registry._primary
                    self.registry._primary = fallback.name
                    result = await self.process_document(file_path, doc_id)
                    # Mark as fallback
                    for page in result.pages:
                        page.ocr_backend = f"{fallback.name} (fallback from {original_primary})"
                    self.registry._primary = original_primary
                    return result
                except Exception as fallback_error:
                    logger.warning(f"Fallback {fallback.name} failed: {fallback_error}")
                    continue

            # All failed
            raise RuntimeError(f"All OCR backends failed. Primary error: {e}")


# Global processor instance
ocr_processor = OCRProcessor()