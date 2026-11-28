"""Documents API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.post("")
async def upload_document():
    """Upload a document to a case."""
    return {"message": "Not implemented yet - Phase 2"}


@router.get("/{doc_id}")
async def get_document(doc_id: str):
    """Get document details."""
    return {"message": "Not implemented yet - Phase 2"}


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    """Delete a document."""
    return {"message": "Not implemented yet - Phase 2"}