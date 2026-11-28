"""Admin API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.get("/config")
async def get_config():
    """Get current configuration."""
    return {"message": "Not implemented yet - Phase 9"}


@router.patch("/config")
async def update_config():
    """Update configuration (rule thresholds, unit tables, etc.)."""
    return {"message": "Not implemented yet - Phase 9"}


@router.get("/logs")
async def get_audit_logs():
    """Get audit logs."""
    return {"message": "Not implemented yet - Phase 9"}


@router.post("/reindex")
async def reindex_knowledge():
    """Reindex knowledge base."""
    return {"message": "Not implemented yet - Phase 9"}