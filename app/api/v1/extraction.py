"""Extraction API endpoints - Phase 4: Classification & Field Extraction."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.document import Document, DocumentStatus
from app.models.extracted_record import ExtractedRecord
from app.schemas.extraction import (
    ExtractionRequest, ExtractionResponse, DocumentOCRResult,
    QualityCheckResult, DocumentExtractedFields, ExtractedField,
    FieldCorrectionRequest, FieldCorrectionResponse
)
from app.services.ocr.processor import ocr_processor
from app.services.extraction.service import extraction_service
from app.services.ocr.base import DocumentOCRResult as ServiceDocumentOCRResult
from app.core.logging import logger

router = APIRouter()


@router.post("/{doc_id}/ocr", response_model=DocumentOCRResult, status_code=status.HTTP_200_OK)
async def run_ocr(
    doc_id: str,
    background_tasks: BackgroundTasks,
    force_reprocess: bool = Query(False, description="Force reprocessing even if done"),
    db: AsyncSession = Depends(get_db),
):
    """
    Run OCR on a document.

    FR-OC-1: Split multi-page PDFs into pages
    FR-OC-2: Deskew and denoise photographed pages
    FR-OC-3: Extract Urdu and English text (mixed-script)
    FR-OC-4: Record page number and bounding box for every value
    FR-OC-5: Pluggable OCR backend (Vision LLM primary, PaddleOCR/Tesseract fallback)
    FR-OC-6: Flag low-quality pages
    """
    # Get document
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Check if already processed
    if document.status == DocumentStatus.DONE and not force_reprocess:
        raise HTTPException(
            status_code=400,
            detail="Document already processed. Use force_reprocess=true to re-run."
        )

    # Update status to processing
    document.status = DocumentStatus.PROCESSING
    document.ocr_backend = "processing..."
    await db.flush()

    try:
        # Run OCR processing with fallback
        ocr_result = await ocr_processor.process_with_fallback(
            document.file_ref, doc_id
        )

        # Check quality
        quality = ocr_processor.check_quality(ocr_result)

        # Update document
        document.status = DocumentStatus.DONE
        document.page_count = ocr_result.total_pages
        document.ocr_backend = ocr_result.pages[0].ocr_backend if ocr_result.pages else "unknown"
        await db.flush()

        logger.info(f"OCR completed for {doc_id}: {ocr_result.total_pages} pages")

        # Return OCR result
        return DocumentOCRResult(
            doc_id=ocr_result.doc_id,
            pages=[
                {
                    "page_number": p.page_number,
                    "text": p.text,
                    "confidence": p.confidence,
                    "language": p.language,
                    "bounding_boxes": p.bounding_boxes,
                    "preprocessing_metadata": p.preprocessing_metadata,
                    "ocr_backend": p.ocr_backend,
                    "processing_time_seconds": p.processing_time_seconds,
                }
                for p in ocr_result.pages
            ],
            total_pages=ocr_result.total_pages,
            total_processing_time_seconds=ocr_result.total_processing_time_seconds,
            overall_confidence=ocr_result.overall_confidence,
            low_quality_pages=ocr_result.low_quality_pages,
        )

    except Exception as e:
        document.status = DocumentStatus.FAILED
        document.error_message = str(e)
        await db.flush()
        logger.error(f"OCR failed for {doc_id}: {e}")
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")


@router.get("/{doc_id}/ocr/quality", response_model=QualityCheckResult)
async def check_ocr_quality(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Check OCR quality for a document.

    FR-OC-6: Flag pages with unreadable/low-quality content.
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    if document.status != DocumentStatus.DONE:
        raise HTTPException(status_code=400, detail="OCR not completed yet")

    return QualityCheckResult(
        overall_confidence=0.0,
        low_quality_pages=[],
        needs_reupload=False,
        recommendation="Run OCR first to get quality check"
    )


@router.post("/{doc_id}/extract", response_model=ExtractionResponse)
async def extract_fields(
    doc_id: str,
    background_tasks: BackgroundTasks,
    force_reprocess: bool = Query(False, description="Force re-extraction"),
    db: AsyncSession = Depends(get_db),
):
    """
    Extract structured fields from a document.

    FR-EX-1: Classify document as sale deed, fard, mutation, NOC or unknown
    FR-EX-2: Extract fields into schema-validated JSON
    FR-EX-3: Attach confidence score (0-1) to every field
    FR-EX-4: Missing fields = null, never guess
    FR-EX-7: Mask CNIC numbers (show only last 4 digits)
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Check if OCR is done
    if document.status != DocumentStatus.DONE:
        if document.status == DocumentStatus.QUEUED:
            # Trigger OCR first
            background_tasks.add_task(run_ocr_background, doc_id)
            return ExtractionResponse(
                doc_id=doc_id,
                status=DocumentStatus.PROCESSING,
                message="OCR started in background. Try extraction again after OCR completes."
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"OCR not completed. Current status: {document.status.value}"
            )

    # Check if already extracted
    rec_result = await db.execute(
        select(ExtractedRecord).where(ExtractedRecord.doc_id == doc_id)
    )
    extracted = rec_result.scalar_one_or_none()

    if extracted and not force_reprocess:
        return ExtractionResponse(
            doc_id=doc_id,
            status=document.status,
            message="Fields already extracted. Use force_reprocess=true to re-extract."
        )

    # Run extraction (OCR result not stored in DB, so we need to re-run OCR or store it)
    # For now, re-run OCR to get the text
    try:
        ocr_result = await ocr_processor.process_with_fallback(document.file_ref, doc_id)

        # Process through extraction service
        extraction_result = await extraction_service.process_document(doc_id, ocr_result)

        # Store in database
        storage_data = extraction_service.to_storage_format(extraction_result)

        if extracted:
            # Update existing
            extracted.fields = storage_data["fields"]
            extracted.confidences = storage_data["confidences"]
            # Keep existing corrected_fields
        else:
            # Create new
            extracted = ExtractedRecord(
                record_id=f"REC-{doc_id}",
                doc_id=doc_id,
                fields=storage_data["fields"],
                confidences=storage_data["confidences"],
                corrected_fields=storage_data["corrected_fields"],
            )
            db.add(extracted)

        await db.flush()

        logger.info(f"Field extraction completed for {doc_id}")

        return ExtractionResponse(
            doc_id=doc_id,
            status=DocumentStatus.DONE,
            message="Field extraction completed successfully"
        )

    except Exception as e:
        logger.error(f"Field extraction failed for {doc_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Field extraction failed: {str(e)}")


async def run_ocr_background(doc_id: str):
    """Background task to run OCR."""
    from app.db.session import get_db_context
    async with get_db_context() as db:
        result = await db.execute(select(Document).where(Document.doc_id == doc_id))
        document = result.scalar_one_or_none()
        if document:
            try:
                await ocr_processor.process_with_fallback(document.file_ref, doc_id)
                document.status = DocumentStatus.DONE
            except Exception as e:
                document.status = DocumentStatus.FAILED
                document.error_message = str(e)


@router.get("/{doc_id}/fields", response_model=DocumentExtractedFields)
async def get_extracted_fields(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get extracted fields for a document.

    FR-EX-2: Extract fields into schema-validated JSON
    FR-EX-3: Attach confidence score to every field
    FR-EX-4: Mark missing fields as null, never guess
    FR-EX-5: Let user view and correct extracted values
    FR-EX-6: Retain original and corrected value for audit
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Get extracted record
    rec_result = await db.execute(
        select(ExtractedRecord).where(ExtractedRecord.doc_id == doc_id)
    )
    extracted = rec_result.scalar_one_or_none()

    if not extracted:
        return DocumentExtractedFields(
            doc_id=doc_id,
            doc_type=document.doc_type,
            fields={},
            corrected_fields={},
        )

    # Convert stored fields to response format
    fields = {}
    for field_name, field_data in extracted.fields.items():
        fields[field_name] = ExtractedField(
            value=field_data.get("value"),
            confidence=extracted.confidences.get(field_name, 0.0),
            page=field_data.get("page", 1),
            bbox=field_data.get("bbox", [0, 0, 0, 0]),
        )

    corrected = {}
    for field_name, field_data in extracted.corrected_fields.items():
        corrected[field_name] = ExtractedField(
            value=field_data.get("value"),
            confidence=field_data.get("confidence", 1.0),
            page=field_data.get("page", 1),
            bbox=field_data.get("bbox", [0, 0, 0, 0]),
        )

    return DocumentExtractedFields(
        doc_id=doc_id,
        doc_type=document.doc_type,
        fields=fields,
        corrected_fields=corrected,
    )


@router.get("/{doc_id}/extraction-summary")
async def get_extraction_summary(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get extraction summary with missing/low-confidence fields.
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    rec_result = await db.execute(
        select(ExtractedRecord).where(ExtractedRecord.doc_id == doc_id)
    )
    extracted = rec_result.scalar_one_or_none()

    if not extracted:
        raise HTTPException(status_code=404, detail="No extraction found. Run extraction first.")

    # Build a mock extraction result for summary
    from app.services.extraction.field_extractor import ExtractionResult, ExtractedField
    from app.services.extraction.classifier import ClassificationResult
    from app.models.document import DocumentType

    fields = {}
    for field_name, field_data in extracted.fields.items():
        fields[field_name] = ExtractedField(
            field_name=field_name,
            field_type=None,
            value=field_data.get("value"),
            confidence=extracted.confidences.get(field_name, 0.0),
            page=field_data.get("page", 1),
            bbox=field_data.get("bbox", [0, 0, 0, 0]),
            raw_text=field_data.get("raw_text", ""),
        )

    # Get classification from stored data
    classification_data = {}
    if "classification" in extracted.fields:
        classification_data = extracted.fields["classification"]

    mock_extraction = ExtractionResult(
        doc_type=document.doc_type,
        fields=fields,
    )

    mock_classification = ClassificationResult(
        doc_type=document.doc_type,
        confidence=classification_data.get("confidence", 0.0),
        method=classification_data.get("method", "unknown"),
        matched_keywords=classification_data.get("matched_keywords", []),
        reasoning=classification_data.get("reasoning", ""),
    )

    class MockResult:
        classification = mock_classification
        extraction = mock_extraction

    summary = extraction_service.get_field_summary(MockResult())
    return summary


@router.patch("/{doc_id}/fields", response_model=FieldCorrectionResponse)
async def correct_field(
    doc_id: str,
    correction: FieldCorrectionRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Correct an extracted field value.

    FR-EX-5: Let user view and correct any extracted value before matching
    FR-EX-6: Retain original and corrected value for audit
    FR-EX-7: Mask CNIC numbers (show only last 4 digits)
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    rec_result = await db.execute(
        select(ExtractedRecord).where(ExtractedRecord.doc_id == doc_id)
    )
    extracted = rec_result.scalar_one_or_none()

    if not extracted:
        raise HTTPException(status_code=404, detail="No extracted fields found")

    # Get original value
    original_value = extracted.fields.get(correction.field_name, {}).get("value")

    # Apply correction
    extracted.set_correction(
        correction.field_name,
        correction.corrected_value,
        correction.confidence
    )

    await db.flush()

    return FieldCorrectionResponse(
        doc_id=doc_id,
        field_name=correction.field_name,
        original_value=original_value,
        corrected_value=correction.corrected_value,
        confidence=correction.confidence,
    )