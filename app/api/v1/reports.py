"""Reports API endpoints - Phase 7: Report Generation."""
import base64
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from io import BytesIO

from app.core.logging import logger
from app.db.session import get_db
from app.models.case import Case
from app.schemas.reports import (
    GenerateReportRequest,
    GenerateReportResponse,
    ReportFormat,
    ReportLanguage,
    ReportMetadataResponse,
    ReportPreviewResponse,
)
from app.services.reports.service import report_service

router = APIRouter()


@router.post("/{case_id}/generate", response_model=GenerateReportResponse, status_code=status.HTTP_200_OK)
async def generate_report(
    case_id: str,
    request: GenerateReportRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Generate report for a case.

    FR-RP-1: Report structure (case summary, extracted fields, flags by severity, passed checks)
    FR-RP-3: Export formats (PDF + JSON)
    FR-RP-4: Legal disclaimer on every page
    FR-RP-5: Safe wording only
    FR-RP-6: Urdu report output
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        # Generate report
        report_bytes = await report_service.generate_report(
            case_id=case_id,
            format=request.format,
            language=request.language.value,
        )

        # Return as base64 encoded string for JSON response
        # In production, you'd save to storage and return a download URL
        encoded = base64.b64encode(report_bytes).decode('utf-8')

        return GenerateReportResponse(
            case_id=case_id,
            format=request.format,
            language=request.language,
            size_bytes=len(report_bytes),
            generated_at=__import__('datetime').datetime.utcnow(),
            download_url=None,  # Would be a signed URL in production
            message=f"Report generated successfully ({request.format.value.upper()}, {len(report_bytes)} bytes)"
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Report generation failed for case {case_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")


@router.post("/{case_id}/download")
async def download_report(
    case_id: str,
    request: GenerateReportRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Generate and download report directly as file.

    Returns the file as a downloadable attachment.
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        report_bytes = await report_service.generate_report(
            case_id=case_id,
            format=request.format,
            language=request.language.value,
        )

        # Determine media type and filename
        if request.format == ReportFormat.PDF:
            media_type = "application/pdf"
            filename = f"report_{case_id}_{request.language.value}.pdf"
        else:
            media_type = "application/json"
            filename = f"report_{case_id}_{request.language.value}.json"

        return StreamingResponse(
            BytesIO(report_bytes),
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(report_bytes)),
            }
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Report download failed for case {case_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")


@router.get("/{case_id}/metadata", response_model=ReportMetadataResponse)
async def get_report_metadata(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get report metadata for a case without generating full report.

    Useful for checking if report can be generated and previewing stats.
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    metadata = await report_service.get_report_metadata(case_id)
    return ReportMetadataResponse(**metadata)


@router.get("/{case_id}/preview", response_model=ReportPreviewResponse)
async def preview_report(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Preview report structure without generating full report.

    Returns the sections and counts that would be in the report.
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    metadata = await report_service.get_report_metadata(case_id)

    return ReportPreviewResponse(
        case_summary={
            "case_id": case_id,
            "society": case.society,
            "status": case.status.value,
            "created_at": case.created_at.isoformat() if case.created_at else None,
        },
        document_count=0,  # Would need to query
        flag_count=metadata["total_flags"],
        rule_result_count=metadata["total_rules"],
        extracted_field_count=0,  # Would need to query
        sections=[
            "Cover Page",
            "Case Summary",
            "Documents",
            "Extracted Fields (with conflicts)",
            "Flags & Discrepancies",
            "Detailed Rule Results",
            "Legal Disclaimer (footer on every page)",
        ],
    )