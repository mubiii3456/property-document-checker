"""API package."""
from fastapi import APIRouter

# Main API router
api_router = APIRouter()

# Import and include sub-routers
from app.api.v1 import admin, cases, documents, extraction, knowledge, matching, reports

api_router.include_router(cases.router, prefix="/cases", tags=["cases"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(extraction.router, prefix="/extraction", tags=["extraction"])
api_router.include_router(matching.router, prefix="/matching", tags=["matching"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
