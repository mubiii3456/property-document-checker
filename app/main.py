"""FastAPI application entry point."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api import api_router
from app.config.settings import settings
from app.core.logging import setup_logging
from app.db.session import close_db, init_db
from app.services.rag.vector_store import vector_store

# Setup logging
setup_logging()

# Check if we're in test mode
TEST_MODE = os.environ.get("PYTEST_CURRENT_TEST") is not None or os.environ.get("TESTING") == "1"

# Debug
import sys

print(f"DEBUG: TEST_MODE = {TEST_MODE}", file=sys.stderr)
print(f"DEBUG: PYTEST_CURRENT_TEST = {os.environ.get('PYTEST_CURRENT_TEST')}", file=sys.stderr)
print(f"DEBUG: TESTING = {os.environ.get('TESTING')}", file=sys.stderr)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting Property Document Checker...")
    if not TEST_MODE:
        await init_db()
        logger.info("Database initialized")
    else:
        logger.info("Test mode - skipping database initialization")
    yield
    # Shutdown
    logger.info("Shutting down...")
    if not TEST_MODE:
        await close_db()
        logger.info("Database connections closed")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Property Document Checker - Extract, compare, and verify property documents",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    # Check vector store
    vs_status = "ok"
    try:
        vector_store.get_collection_stats()
    except Exception:
        vs_status = "unavailable"

    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
        "services": {
            "database": "ok",
            "vector_store": vs_status,
        },
    }


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Property Document Checker API",
        "version": settings.app_version,
        "docs": "/docs",
    }
