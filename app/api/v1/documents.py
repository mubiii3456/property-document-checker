"""Documents API endpoints - Phase 2: Upload & Case Management."""
import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status, Form
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.case import Case, CaseStatus
from app.models.document import Document, DocumentType, DocumentStatus
from app.schemas.document import DocumentResponse, DocumentListResponse, DocumentUploadRequest, DocumentStatusUpdate
from app.config.settings import settings
from app.core.logging import logger

router = APIRouter()

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "application/pdf": [".pdf"],
    "image/jpeg": [".jpg", ".jpeg"],
    "image/png": [".png"],
}

# Max file size in bytes
MAX_FILE_SIZE = settings.storage.max_file_size_mb * 1024 * 1024


def validate_file(file: UploadFile) -> tuple[str, str]:
    """Validate uploaded file and return (mime_type, extension)."""
    # Check content type
    content_type = file.content_type or ""
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {content_type}. Allowed: PDF, JPG, PNG"
        )

    # Check extension
    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    allowed_exts = ALLOWED_MIME_TYPES[content_type]
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension {ext} doesn't match content type {content_type}"
        )

    return content_type, ext


async def save_upload_file(file: UploadFile, case_id: str, doc_id: str) -> tuple[str, int]:
    """Save uploaded file to disk and return (file_path, file_size)."""
    # Create upload directory
    upload_dir = Path(settings.storage.upload_dir) / case_id
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Generate safe filename
    ext = Path(file.filename or "").suffix.lower()
    safe_filename = f"{doc_id}{ext}"
    file_path = upload_dir / safe_filename

    # Save file in chunks to handle large files
    file_size = 0
    try:
        with open(file_path, "wb") as buffer:
            while chunk := await file.read(8192):
                file_size += len(chunk)
                # Check size limit
                if file_size > MAX_FILE_SIZE:
                    buffer.close()
                    file_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File size exceeds {settings.storage.max_file_size_mb}MB limit"
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file"
        )

    return str(file_path), file_size


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    case_id: str = Form(...),
    doc_type: Optional[DocumentType] = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a document to a case.

    FR-UP-2: Accept PDF, JPG, PNG up to 10MB each, 10 files per case
    FR-UP-3: Reject unsupported/corrupted files with clear error
    FR-UP-4: Label each file with document type or auto-detect
    """
    # Verify case exists
    case_result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = case_result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Check file count limit (FR-UP-2: max 10 files per case)
    count_result = await db.execute(
        select(func.count(Document.id)).where(Document.case_id == case_id)
    )
    file_count = count_result.scalar() or 0
    if file_count >= settings.storage.max_files_per_case:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.storage.max_files_per_case} files per case allowed"
        )

    # Validate file (FR-UP-3)
    mime_type, ext = validate_file(file)

    # Generate document ID
    doc_id = f"DOC-{uuid.uuid4().hex[:8].upper()}"

    # Save file
    file_path, file_size = await save_upload_file(file, case_id, doc_id)

    # Create document record
    document = Document(
        doc_id=doc_id,
        case_id=case_id,
        file_ref=file_path,
        original_filename=file.filename or "unknown",
        mime_type=mime_type,
        file_size=file_size,
        doc_type=doc_type or DocumentType.UNKNOWN,
        status=DocumentStatus.QUEUED,
    )

    db.add(document)
    await db.flush()
    await db.refresh(document)

    logger.info(f"Document uploaded: {doc_id} ({file.filename}, {file_size} bytes) for case {case_id}")
    return document


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    case_id: Optional[str] = Query(None, description="Filter by case ID"),
    status_filter: Optional[DocumentStatus] = Query(None, alias="status"),
    doc_type: Optional[DocumentType] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List documents with optional filters."""
    query = select(Document)
    count_query = select(func.count(Document.id))

    if case_id:
        query = query.where(Document.case_id == case_id)
        count_query = count_query.where(Document.case_id == case_id)

    if status_filter:
        query = query.where(Document.status == status_filter)
        count_query = count_query.where(Document.status == status_filter)

    if doc_type:
        query = query.where(Document.doc_type == doc_type)
        count_query = count_query.where(Document.doc_type == doc_type)

    query = query.order_by(Document.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    documents = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    return DocumentListResponse(
        documents=documents,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get document details by ID."""
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return document


@router.patch("/{doc_id}", response_model=DocumentResponse)
async def update_document(
    doc_id: str,
    update_data: DocumentStatusUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update document status and metadata (e.g., after OCR processing)."""
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Update fields
    update_dict = update_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(document, field, value)

    await db.flush()
    await db.refresh(document)
    return document


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a document and its file.

    Part of FR-UP-5: Delete case and all its files (also handles individual doc deletion)
    """
    result = await db.execute(select(Document).where(Document.doc_id == doc_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete physical file
    try:
        file_path = Path(document.file_ref)
        if file_path.exists():
            file_path.unlink()
            # Try to remove empty case directory
            case_dir = file_path.parent
            if case_dir.exists() and not any(case_dir.iterdir()):
                case_dir.rmdir()
    except Exception as e:
        logger.warning(f"Failed to delete file {document.file_ref}: {e}")

    # Delete database record (cascade will handle extracted_record)
    await db.delete(document)
    logger.info(f"Document deleted: {doc_id}")


@router.get("/case/{case_id}/status", response_model=List[DocumentResponse])
async def get_case_documents_status(
    case_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get processing status for all documents in a case.

    FR-UP-6: Show processing status per document (queued, processing, done, failed)
    """
    # Verify case exists
    case_result = await db.execute(select(Case).where(Case.case_id == case_id))
    case = case_result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    result = await db.execute(
        select(Document)
        .where(Document.case_id == case_id)
        .order_by(Document.created_at)
    )
    documents = result.scalars().all()
    return documents