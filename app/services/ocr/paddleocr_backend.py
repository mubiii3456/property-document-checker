"""PaddleOCR backend for Urdu/English OCR."""
import time
from pathlib import Path
from typing import List
import numpy as np

from app.services.ocr.base import OCRBackend, OCRResult, DocumentOCRResult, ocr_registry
from app.config.settings import settings


class PaddleOCRBackend(OCRBackend):
    """PaddleOCR backend with Urdu support."""

    def __init__(self):
        self._ocr = None
        self._initialized = False

    def _init_ocr(self):
        """Lazy initialization of PaddleOCR."""
        if self._initialized:
            return
        try:
            from paddleocr import PaddleOCR
            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang=settings.ocr.paddleocr_lang,  # ["ur", "en"]
                use_gpu=False,
                show_log=False,
            )
            self._initialized = True
        except ImportError:
            raise RuntimeError("PaddleOCR not installed. Run: pip install paddleocr")

    @property
    def name(self) -> str:
        return "paddleocr"

    async def process_image(self, image, page_number: int) -> OCRResult:
        """Process a single image using PaddleOCR."""
        self._init_ocr()
        start_time = time.time()

        # Convert PIL to numpy if needed
        if hasattr(image, 'convert'):
            image = np.array(image)

        # Run OCR
        result = self._ocr.ocr(image, cls=True)

        # Parse results
        texts = []
        bounding_boxes = []
        confidences = []

        if result and result[0]:
            for line in result[0]:
                bbox = line[0]  # [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                text = line[1][0]
                confidence = line[1][1]

                texts.append(text)
                confidences.append(confidence)
                # Convert bbox to [x1, y1, x2, y2] format
                x_coords = [p[0] for p in bbox]
                y_coords = [p[1] for p in bbox]
                bounding_boxes.append({
                    "text": text,
                    "bbox": [min(x_coords), min(y_coords), max(x_coords), max(y_coords)],
                    "confidence": confidence,
                })

        full_text = "\n".join(texts)
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Detect language (simplified)
        has_urdu = any('؀' <= c <= 'ۿ' for c in full_text)
        has_english = any('a' <= c.lower() <= 'z' for c in full_text)
        language = "urdu" if has_urdu and not has_english else ("english" if has_english and not has_urdu else "mixed")

        return OCRResult(
            text=full_text,
            confidence=avg_confidence,
            language=language,
            bounding_boxes=bounding_boxes,
            page_number=page_number,
        )

    async def process_pdf(self, pdf_path: str) -> DocumentOCRResult:
        """Process a multi-page PDF."""
        start_time = time.time()

        # Convert PDF to images first
        import pdfplumber
        pages_results = []

        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                page_image = page.to_image(resolution=300).original
                page_result = await self.process_image(page_image, i + 1)
                pages_results.append(page_result)

        processing_time = time.time() - start_time

        return DocumentOCRResult(
            doc_id=Path(pdf_path).stem,
            pages=pages_results,
            total_pages=len(pages_results),
            backend_used=self.name,
            processing_time_seconds=processing_time,
        )

    async def health_check(self) -> bool:
        """Check if PaddleOCR is available."""
        try:
            self._init_ocr()
            return self._ocr is not None
        except Exception:
            return False


# Register as fallback
ocr_registry.register(PaddleOCRBackend(), is_fallback=True)