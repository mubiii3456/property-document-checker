"""Matching API endpoints - stub for Phase 1."""
from fastapi import APIRouter

router = APIRouter()


@router.post("/{case_id}/run")
async def run_matching(case_id: str):
    """Run cross-document matching for a case."""
    return {"message": "Not implemented yet - Phase 6"}


@router.get("/{case_id}/flags")
async def get_flags(case_id: str):
    """Get all flags for a case."""
    return {"message": "Not implemented yet - Phase 6"}


@router.get("/{case_id}/rule-results")
async def get_rule_results(case_id: str):
    """Get all rule results for a case."""
    return {"message": "Not implemented yet - Phase 6"}