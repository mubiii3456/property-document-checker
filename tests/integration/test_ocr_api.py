"""Integration tests for OCR/Extraction API (Phase 3)."""
import pytest
import cv2
from unittest.mock import patch, AsyncMock, MagicMock

from app.services.preprocessing.image_processing import (
    ImagePreprocessor, split_pdf_pages, get_pdf_page_count, preprocessor
)
from PIL import Image
import numpy as np


class TestPreprocessing:
    """Tests for image preprocessing (FR-OC-1, FR-OC-2)."""

    def test_preprocessor_initialization(self):
        """Test preprocessor can be initialized with options."""
        preprocessor = ImagePreprocessor(
            deskew=True,
            denoise=True,
            enhance_contrast=True,
            target_dpi=300,
        )
        assert preprocessor.deskew == True
        assert preprocessor.denoise == True
        assert preprocessor.enhance_contrast == True
        assert preprocessor.target_dpi == 300

    def test_preprocess_image_pipeline(self):
        """Test full preprocessing pipeline (FR-OC-2)."""
        # Create a test image
        img = Image.new('RGB', (200, 200), color='white')

        preprocessor = ImagePreprocessor(deskew=True, denoise=True, enhance_contrast=True)
        processed, metadata = preprocessor.preprocess(img)

        assert processed.size == (200, 200)
        assert "deskew_angle" in metadata
        assert "denoised" in metadata
        assert metadata["denoised"] == True
        assert "contrast_enhanced" in metadata
        assert metadata["contrast_enhanced"] == True
        assert "original_size" in metadata
        assert "processed_size" in metadata

    def test_deskew_image(self):
        """Test deskewing (FR-OC-2)."""
        from app.services.preprocessing.image_processing import ImagePreprocessor
        import cv2
        import numpy as np

        # Create a slightly rotated image with text
        img = Image.new('RGB', (300, 100), color='white')
        # Add some text-like content
        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        draw.rectangle([50, 30, 250, 70], fill='black')

        preprocessor = ImagePreprocessor(deskew=True, denoise=False, enhance_contrast=False)

        # This should not crash
        processed, metadata = preprocessor.preprocess(img)
        assert "deskew_angle" in metadata

    def test_denoise_image(self):
        """Test denoising (FR-OC-2)."""
        img = Image.new('RGB', (100, 100), color='white')
        # Add noise
        arr = np.array(img)
        noise = np.random.randint(0, 50, arr.shape, dtype=np.uint8)
        noisy_arr = cv2.add(arr, noise)
        noisy_img = Image.fromarray(noisy_arr)

        preprocessor = ImagePreprocessor(deskew=False, denoise=True, enhance_contrast=False)
        processed, metadata = preprocessor.preprocess(noisy_img)

        assert metadata["denoised"] == True

    def test_enhance_contrast(self):
        """Test contrast enhancement (FR-OC-2)."""
        img = Image.new('RGB', (100, 100), color='gray')

        preprocessor = ImagePreprocessor(deskew=False, denoise=False, enhance_contrast=True)
        processed, metadata = preprocessor.preprocess(img)

        assert metadata["contrast_enhanced"] == True

    def test_pil_cv2_conversion(self):
        """Test PIL to OpenCV conversion."""
        img = Image.new('RGB', (100, 100), color='red')

        cv_image = preprocessor.pil_to_cv2(img)
        assert cv_image.shape == (100, 100, 3)
        # Red in RGB is (255, 0, 0), in BGR it's (0, 0, 255)
        assert cv_image[0, 0, 2] == 255  # Blue channel in BGR = Red in RGB

        back_to_pil = preprocessor.cv2_to_pil(cv_image)
        assert back_to_pil.size == (100, 100)

    def test_global_preprocessor_instance(self):
        """Test global preprocessor instance exists."""
        from app.services.preprocessing.image_processing import preprocessor as global_preprocessor
        assert global_preprocessor is not None
        assert isinstance(global_preprocessor, ImagePreprocessor)


class TestOCRProcessor:
    """Tests for OCR processor (FR-OC-3, FR-OC-4, FR-OC-5, FR-OC-6)."""

    def test_ocr_processor_initialization(self):
        """Test OCR processor initializes with registry."""
        from app.services.ocr.processor import OCRProcessor, ocr_processor
        assert ocr_processor is not None
        assert isinstance(ocr_processor, OCRProcessor)
        assert ocr_processor.registry is not None
        assert ocr_processor.preprocessor is not None

    def test_page_ocr_result_dataclass(self):
        """Test PageOCRResult dataclass."""
        from app.services.ocr.processor import PageOCRResult

        result = PageOCRResult(
            page_number=1,
            text="Test text",
            confidence=0.9,
            language="en",
            bounding_boxes=[{"text": "Test", "bbox": [0, 0, 10, 20], "confidence": 0.9}],
            preprocessing_metadata={"deskew_angle": 0.0},
            ocr_backend="vision_llm",
            processing_time_seconds=1.0,
        )
        assert result.page_number == 1
        assert result.confidence == 0.9

    def test_document_ocr_result_dataclass(self):
        """Test DocumentOCRResult dataclass."""
        from app.services.ocr.processor import DocumentOCRResult, PageOCRResult

        page = PageOCRResult(
            page_number=1,
            text="Test",
            confidence=0.9,
            language="en",
            bounding_boxes=[],
            preprocessing_metadata={},
            ocr_backend="vision_llm",
            processing_time_seconds=1.0,
        )

        result = DocumentOCRResult(
            doc_id="DOC-001",
            pages=[page],
            total_pages=1,
            total_processing_time_seconds=1.0,
            overall_confidence=0.9,
            low_quality_pages=[],
        )
        assert result.doc_id == "DOC-001"
        assert result.total_pages == 1
        assert result.overall_confidence == 0.9


class TestOCRQualityCheck:
    """Tests for OCR quality checking (FR-OC-6)."""

    def test_quality_check_high_confidence(self):
        """Test quality check passes for high confidence."""
        from app.services.ocr.processor import OCRProcessor, DocumentOCRResult, PageOCRResult
        from app.config.settings import settings

        processor = OCRProcessor()

        # Create result with high confidence
        page = PageOCRResult(
            page_number=1,
            text="Clear text",
            confidence=0.95,
            language="en",
            bounding_boxes=[],
            preprocessing_metadata={},
            ocr_backend="vision_llm",
            processing_time_seconds=1.0,
        )

        result = DocumentOCRResult(
            doc_id="DOC-001",
            pages=[page],
            total_pages=1,
            total_processing_time_seconds=1.0,
            overall_confidence=0.95,
            low_quality_pages=[],
        )

        quality = processor.check_quality(result)
        assert quality["needs_reupload"] == False
        assert quality["overall_confidence"] == 0.95
        assert len(quality["low_quality_pages"]) == 0

    def test_quality_check_low_confidence(self):
        """Test quality check flags low confidence (FR-OC-6)."""
        from app.services.ocr.processor import OCRProcessor, DocumentOCRResult, PageOCRResult

        processor = OCRProcessor()

        # Create result with low confidence (below default 0.75 threshold)
        page = PageOCRResult(
            page_number=1,
            text="Blurry text",
            confidence=0.5,
            language="en",
            bounding_boxes=[],
            preprocessing_metadata={},
            ocr_backend="vision_llm",
            processing_time_seconds=1.0,
        )

        result = DocumentOCRResult(
            doc_id="DOC-001",
            pages=[page],
            total_pages=1,
            total_processing_time_seconds=1.0,
            overall_confidence=0.5,
            low_quality_pages=[1],
        )

        quality = processor.check_quality(result)
        assert quality["needs_reupload"] == True
        assert quality["overall_confidence"] == 0.5
        assert len(quality["low_quality_pages"]) == 1
        assert quality["low_quality_pages"][0]["page"] == 1
        assert "clearer" in quality["recommendation"].lower()

    def test_quality_check_multiple_pages(self):
        """Test quality check with multiple pages, some low quality."""
        from app.services.ocr.processor import OCRProcessor, DocumentOCRResult, PageOCRResult

        processor = OCRProcessor()

        pages = [
            PageOCRResult(
                page_number=1,
                text="Clear page",
                confidence=0.95,
                language="en",
                bounding_boxes=[],
                preprocessing_metadata={},
                ocr_backend="vision_llm",
                processing_time_seconds=1.0,
            ),
            PageOCRResult(
                page_number=2,
                text="Blurry page",
                confidence=0.4,
                language="en",
                bounding_boxes=[],
                preprocessing_metadata={},
                ocr_backend="vision_llm",
                processing_time_seconds=1.0,
            ),
        ]

        result = DocumentOCRResult(
            doc_id="DOC-001",
            pages=pages,
            total_pages=2,
            total_processing_time_seconds=2.0,
            overall_confidence=0.675,
            low_quality_pages=[2],
        )

        quality = processor.check_quality(result)
        assert quality["needs_reupload"] == True
        assert len(quality["low_quality_pages"]) == 1
        assert quality["low_quality_pages"][0]["page"] == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])