"""Extraction API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.post("/{doc_id}/extract")
async def extract_fields(doc_id: str):
    """Extract fields from a document."""
    return {"message": "Not implemented yet - Phase 3/4"}


@router.get("/{doc_id}/fields")
async def get_extracted_fields(doc_id: str):
    """Get extracted fields for a document."""
    return {"message": "Not implemented yet - Phase 4"}


@router.patch("/{doc_id}/fields")
async def correct_fields(doc_id: str):
    """Correct extracted fields."""
    return {"message": "Not implemented yet - Phase 4"}