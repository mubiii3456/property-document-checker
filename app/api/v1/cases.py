"""Cases API endpoints."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.case import Case, CaseStatus
from app.schemas.case import CaseCreate, CaseResponse, CaseUpdate, CaseListResponse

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
    """Delete a case and all associated data."""
    result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = result.scalar_one_or_none()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Cascade delete will handle documents, flags, etc.
    await db.delete(case)