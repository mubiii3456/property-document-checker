"""Extraction service - orchestrates classification and field extraction."""
import time
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from app.services.ocr.base import DocumentOCRResult
from app.services.extraction.classifier import document_classifier, ClassificationResult
from app.services.extraction.field_extractor import field_extractor, ExtractionResult, ExtractedField
from app.models.document import DocumentType
from app.core.logging import logger


@dataclass
class DocumentExtractionResult:
    """Complete extraction result for a document."""
    doc_id: str
    classification: ClassificationResult
    extraction: ExtractionResult
    ocr_result: Optional[DocumentOCRResult]
    total_processing_time_seconds: float


class ExtractionService:
    """
    High-level extraction service.

    FR-EX-1: Classify document type
    FR-EX-2: Extract schema-validated fields
    FR-EX-3: Attach confidence scores
    FR-EX-4: Missing fields = null
    FR-EX-5: User correction support (via audit trail)
    FR-EX-6: Audit trail (original + corrected)
    FR-EX-7: CNIC masking
    """

    def __init__(self):
        self.classifier = document_classifier
        self.extractor = field_extractor

    async def process_document(
        self,
        doc_id: str,
        ocr_result: DocumentOCRResult,
    ) -> DocumentExtractionResult:
        """
        Process a document through classification and field extraction.
        """
        start_time = time.time()

        # Combine text from all pages
        full_text = "\n\n".join(page.text for page in ocr_result.pages)

        # Classify document (FR-EX-1)
        classification = await self.classifier.classify(full_text)

        # Extract fields (FR-EX-2, FR-EX-3, FR-EX-4)
        extraction = self.extractor.extract_fields(
            ocr_text=full_text,
            doc_type=classification.doc_type,
            page_number=1,  # TODO: handle multi-page
            bounding_boxes=[],  # TODO: combine from all pages
        )

        total_time = time.time() - start_time

        result = DocumentExtractionResult(
            doc_id=doc_id,
            classification=classification,
            extraction=extraction,
            ocr_result=ocr_result,
            total_processing_time_seconds=total_time,
        )

        logger.info(
            f"Extraction complete for {doc_id}: "
            f"type={classification.doc_type.value}, "
            f"fields={len(extraction.fields)}, "
            f"time={total_time:.2f}s"
        )

        return result

    def to_storage_format(self, result: DocumentExtractionResult) -> Dict[str, Any]:
        """Convert extraction result to storage format (for ExtractedRecord)."""
        fields = {}
        confidences = {}

        for field_name, field in result.extraction.fields.items():
            fields[field_name] = {
                "value": field.value,
                "confidence": field.confidence,
                "page": field.page,
                "bbox": field.bbox,
                "raw_text": field.raw_text,
                "field_type": field.field_type.value,
            }
            confidences[field_name] = field.confidence

        return {
            "fields": fields,
            "confidences": confidences,
            "corrected_fields": {},
            "classification": {
                "doc_type": result.classification.doc_type.value,
                "confidence": result.classification.confidence,
                "method": result.classification.method.value,
                "matched_keywords": result.classification.matched_keywords,
                "reasoning": result.classification.reasoning,
            },
        }

    def get_field_summary(self, result: DocumentExtractionResult) -> Dict[str, Any]:
        """Get summary of extracted fields for API response."""
        extracted = {}
        missing = []
        low_confidence = []

        for field_name, field in result.extraction.fields.items():
            if field.value is not None:
                extracted[field_name] = {
                    "value": field.value,
                    "confidence": field.confidence,
                    "page": field.page,
                }
                if field.confidence < 0.75:
                    low_confidence.append(field_name)
            else:
                missing.append(field_name)

        return {
            "doc_type": result.classification.doc_type.value,
            "classification_confidence": result.classification.confidence,
            "extracted_fields": extracted,
            "missing_fields": missing,
            "low_confidence_fields": low_confidence,
            "total_fields": len(result.extraction.fields),
            "extracted_count": len(extracted),
        }


# Global extraction service instance
extraction_service = ExtractionService()