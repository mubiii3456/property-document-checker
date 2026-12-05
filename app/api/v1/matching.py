"""Matching API endpoints - Phase 6: Cross-Document Matching & Red Flags."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.db.session import get_db
from app.models.case import Case
from app.schemas.matching import (
    FlagListResponse,
    FlagResponse,
    MatchingRunRequest,
    MatchingRunResponse,
    MatchingSummaryResponse,
    RuleResultListResponse,
    RuleResultResponse,
)
from app.services.matching.service import matching_service

router = APIRouter()


@router.post("/{case_id}/run", response_model=MatchingRunResponse, status_code=status.HTTP_200_OK)
async def run_matching(
    case_id: str,
    request: MatchingRunRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Run cross-document matching for a case.

    Executes all business rules (BR-01 to BR-11) and generates flags for failures.
    """
    _ = request  # Acknowledge request parameter for future force_rerun support
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Check if case has documents with extractions
    from app.models.document import Document
    from app.models.extracted_record import ExtractedRecord

    doc_result = await db.execute(
        Document.__table__.select().where(Document.case_id == case_id)
    )
    documents = doc_result.scalars().all()

    if not documents:
        raise HTTPException(status_code=400, detail="No documents in case")

    # Check if at least one document has extraction
    has_extraction = False
    for doc in documents:
        rec_result = await db.execute(
            ExtractedRecord.__table__.select().where(ExtractedRecord.doc_id == doc.doc_id)
        )
        if rec_result.scalar_one_or_none():
            has_extraction = True
            break

    if not has_extraction:
        raise HTTPException(
            status_code=400,
            detail="No extracted fields found. Run extraction on documents first."
        )

    try:
        result = await matching_service.run_matching(case_id, db)

        return MatchingRunResponse(
            case_id=case_id,
            total_rules=result.total_rules,
            passed=result.passed,
            failed=result.failed,
            not_checked=result.not_checked,
            errors=result.errors,
            flags_created=len(result.flags_created),
            flag_ids=result.flags_created,
            message=f"Matching completed: {result.passed} passed, {result.failed} failed, {result.not_checked} not checked"
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Matching failed for case {case_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Matching failed: {str(e)}")


@router.get("/{case_id}/summary", response_model=MatchingSummaryResponse)
async def get_matching_summary(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get matching summary for a case.

    Returns overview of flags, rule results, and statistics.
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    summary = await matching_service.get_matching_summary(case_id, db)
    return MatchingSummaryResponse(**summary)


@router.get("/{case_id}/flags", response_model=FlagListResponse)
async def get_flags(
    case_id: str,
    severity: str | None = Query(None, description="Filter by severity: high, medium, low"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status: open, reviewed, resolved, false_positive"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Get all flags for a case with optional filters.
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    flags = await matching_service.get_flags(case_id, db)

    # Apply filters
    if severity:
        flags = [f for f in flags if f.severity.value == severity.lower()]
    if status_filter:
        flags = [f for f in flags if f.status.value == status_filter.lower()]

    total = len(flags)
    flags = flags[skip:skip + limit]

    return FlagListResponse(
        flags=[
            FlagResponse(
                flag_id=f.flag_id,
                case_id=f.case_id,
                rule_id=f.rule_id,
                severity=f.severity,
                title=f.title,
                description=f.description,
                evidence=f.evidence,
                confidence=f.confidence,
                suggested_next_step=f.suggested_next_step,
                status=f.status,
                user_feedback=f.user_feedback,
                created_at=f.created_at,
                updated_at=f.updated_at,
            )
            for f in flags
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{case_id}/rule-results", response_model=RuleResultListResponse)
async def get_rule_results(
    case_id: str,
    result_filter: str | None = Query(None, alias="result", description="Filter by result: pass, fail, not_checked, error"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get all rule results for a case.

    FR-MT-10: Rule result listing (Pass/fail/not-checked for all rules)
    """
    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    rule_results = await matching_service.get_rule_results(case_id, db)

    if result_filter:
        rule_results = [r for r in rule_results if r.result.value == result_filter.lower()]

    return RuleResultListResponse(
        rule_results=[
            RuleResultResponse(
                rule_id=r.rule_id,
                result=r.result,
                details=r.details,
                fields_compared=r.fields_compared,
            )
            for r in rule_results
        ],
        total=len(rule_results),
    )


@router.patch("/{case_id}/flags/{flag_id}", response_model=FlagResponse)
async def update_flag_status(
    case_id: str,
    flag_id: str,
    status: str = Query(..., description="New status: open, reviewed, resolved, false_positive"),
    user_feedback: str | None = Query(None, description="Feedback: useful, not_useful, wrong"),
    db: AsyncSession = Depends(get_db),
):
    """
    Update flag status and optional user feedback.
    """
    from sqlalchemy import select

    from app.models.flag import Flag, FlagStatus

    # Verify case exists
    case_result = await db.execute(
        Case.__table__.select().where(Case.case_id == case_id)
    )
    case = case_result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Get flag
    flag_result = await db.execute(
        select(Flag).where(Flag.flag_id == flag_id, Flag.case_id == case_id)
    )
    flag = flag_result.scalar_one_or_none()

    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found")

    # Validate status
    try:
        new_status = FlagStatus(status.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    flag.status = new_status
    if user_feedback:
        flag.user_feedback = user_feedback

    await db.flush()
    await db.refresh(flag)

    return FlagResponse(
        flag_id=flag.flag_id,
        case_id=flag.case_id,
        rule_id=flag.rule_id,
        severity=flag.severity,
        title=flag.title,
        description=flag.description,
        evidence=flag.evidence,
        confidence=flag.confidence,
        suggested_next_step=flag.suggested_next_step,
        status=flag.status,
        user_feedback=flag.user_feedback,
        created_at=flag.created_at,
        updated_at=flag.updated_at,
    )
