"""Reports API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.post("/{case_id}/generate")
async def generate_report(case_id: str):
    """Generate report for a case."""
    return {"message": "Not implemented yet - Phase 7"}


@router.get("/{case_id}/report")
async def get_report(case_id: str):
    """Get generated report."""
    return {"message": "Not implemented yet - Phase 7"}


@router.get("/{case_id}/export")
async def export_report(case_id: str, format: str = "pdf"):
    """Export report as PDF or JSON."""
    return {"message": "Not implemented yet - Phase 7"}