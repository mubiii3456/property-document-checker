"""Cases API endpoints."""
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.case import Case, CaseStatus
from app.models.document import Document
from app.schemas.case import CaseCreate, CaseResponse, CaseUpdate, CaseListResponse
from app.config.settings import settings
from app.core.logging import logger

router = APIRouter()


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    case_data: CaseCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new case for a property."""
    case = Case(
        case_id=case_data.case_id,
        society=case_data.society,
        status=CaseStatus.DRAFT,
    )
    db.add(case)
    await db.flush()
    await db.refresh(case)
    return case


@router.get("", response_model=CaseListResponse)
async def list_cases(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[CaseStatus] = None,
    society: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List cases with optional filters."""
    query = select(Case)
    count_query = select(func.count(Case.id))

    if status:
        query = query.where(Case.status == status)
        count_query = count_query.where(Case.status == status)

    if society:
        query = query.where(Case.society == society)
        count_query = count_query.where(Case.society == society)

    query = query.order_by(Case.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    cases = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    return CaseListResponse(
        cases=cases,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a case by ID."""
    result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return case


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: str,
    case_update: CaseUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a case."""
    result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    update_data = case_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(case, field, value)

    await db.flush()
    await db.refresh(case)
    return case


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a case and all associated data including files.

    FR-UP-5: Delete case and all its files
    NFR-PR-2: Deletion removes files, extracted data and report within 1 minute
    """
    result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Get all documents to delete their files
    doc_result = await db.execute(select(Document).where(Document.case_id == case_id))
    documents = doc_result.scalars().all()

    # Delete physical files
    for doc in documents:
        try:
            file_path = Path(doc.file_ref)
            if file_path.exists():
                file_path.unlink()
        except Exception as e:
            logger.warning(f"Failed to delete file {doc.file_ref}: {e}")

    # Delete case upload directory
    try:
        case_upload_dir = Path(settings.storage.upload_dir) / case_id
        if case_upload_dir.exists():
            shutil.rmtree(case_upload_dir)
    except Exception as e:
        logger.warning(f"Failed to delete case upload directory: {e}")

    # Cascade delete will handle documents, flags, rule_results, extracted_records
    await db.delete(case)
    logger.info(f"Case deleted: {case_id} with {len(documents)} documents")