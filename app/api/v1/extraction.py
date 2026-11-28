"""Extraction API endpoints - Phase 3: Preprocessing & OCR."""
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

        # Store raw OCR result in extracted_record (will be replaced by structured extraction in Phase 4)
        # For now, we create a placeholder record
        from app.models.extracted_record import ExtractedRecord
        extracted = ExtractedRecord(
            record_id=f"REC-{doc_id}",
            doc_id=doc_id,
            fields={},
            confidences={},
            corrected_fields={},
        )
        db.add(extracted)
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

    # Re-run quality check on stored result
    # For now, return basic info - in Phase 4 we'll have stored OCR results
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
    db: AsyncSession = Depends(get_db),
):
    """
    Extract structured fields from a document (Phase 4 preview).

    This endpoint will be fully implemented in Phase 4.
    For now, it runs OCR if not done and returns status.
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    if document.status == DocumentStatus.QUEUED:
        # Trigger OCR in background
        background_tasks.add_task(run_ocr_background, doc_id)
        return ExtractionResponse(
            doc_id=doc_id,
            status=DocumentStatus.PROCESSING,
            message="OCR started in background"
        )

    return ExtractionResponse(
        doc_id=doc_id,
        status=document.status,
        message=f"Document status: {document.status.value}"
    )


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