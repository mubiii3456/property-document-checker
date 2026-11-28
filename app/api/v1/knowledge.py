"""Knowledge Assistant API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.post("/ask")
async def ask_question():
    """Ask a question to the knowledge assistant."""
    return {"message": "Not implemented yet - Phase 8"}


@router.post("/explain/{flag_id}")
async def explain_flag(flag_id: str):
    """Explain a specific flag."""
    return {"message": "Not implemented yet - Phase 8"}


@router.post("/documents")
async def add_knowledge_document():
    """Add a document to knowledge base (admin)."""
    return {"message": "Not implemented yet - Phase 8"}