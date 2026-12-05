"""Tesseract OCR backend for Urdu/English OCR."""
import time
from pathlib import Path

import pytesseract
from PIL import Image

from app.config.settings import settings
from app.services.ocr.base import DocumentOCRResult, OCRBackend, OCRResult, ocr_registry


class TesseractBackend(OCRBackend):
    """Tesseract OCR backend with Urdu support."""

    @property
    def name(self) -> str:
        return "tesseract"

    async def process_image(self, image: Image.Image, page_number: int) -> OCRResult:
        """Process a single image using Tesseract."""
        start_time = time.time()

        # Run Tesseract with Urdu+English
        # Use --psm 6 for single uniform block of text
        custom_config = f'--psm 6 -l {settings.ocr.tesseract_lang}'

        # Get detailed output with bounding boxes
        data = pytesseract.image_to_data(
            image,
            config=custom_config,
            output_type=pytesseract.Output.DICT
        )

        # Parse results
        texts = []
        bounding_boxes = []
        confidences = []

        n_boxes = len(data['text'])
        for i in range(n_boxes):
            text = data['text'][i].strip()
            conf = int(data['conf'][i])
            if text and conf > 0:
                texts.append(text)
                confidences.append(conf / 100.0)
                bounding_boxes.append({
                    "text": text,
                    "bbox": [
                        data['left'][i],
                        data['top'][i],
                        data['left'][i] + data['width'][i],
                        data['top'][i] + data['height'][i],
                    ],
                    "confidence": conf / 100.0,
                })

        full_text = " ".join(texts)
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Detect language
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
        """Check if Tesseract is available."""
        try:
            # Check tesseract version and available languages
            version = pytesseract.get_tesseract_version()
            langs = pytesseract.get_languages(config='')
            return version is not None and ('urd' in langs or 'ara' in langs)
        except Exception:
            return False


# Register as fallback
ocr_registry.register(TesseractBackend(), is_fallback=True)
