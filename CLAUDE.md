# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Property Document Checker (PDC)** - A web application for extracting data from property documents, comparing them across documents, and reporting inconsistencies with evidence.

**Current Phase**: Phase 5 - Normalization (completed), moving to Phase 6 - Cross-Document Matching

## Quick Commands

### Development Setup
```bash
# With Docker (recommended)
cp .env.example .env
docker-compose up -d
# API at http://localhost:8000/docs

# Without Docker
pip install -e .
python -c "import asyncio; from app.db.session import init_db; asyncio.run(init_db())"
uvicorn app.main:app --reload
```

### Testing
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/unit/test_normalization.py

# Run with coverage
pytest --cov=app --cov-report=term-missing

# Run integration tests only
pytest tests/integration/
```

### Linting & Type Checking
```bash
# Lint with ruff
ruff check .

# Format with ruff
ruff format .

# Type check with mypy
mypy app/
```

### Database Migrations
```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Check current revision
alembic current
```

### Running Services (with Docker)
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api

# Stop services
docker-compose down

# Rebuild and restart
docker-compose up -d --build
```

## Architecture

### High-Level Structure
```
app/
├── api/v1/              # REST API endpoints (FastAPI)
│   ├── cases.py         # Case CRUD
│   ├── documents.py     # Document upload/management
│   ├── extraction.py    # Field extraction from documents
│   ├── matching.py      # Cross-document matching (Phase 6)
│   ├── reports.py       # Report generation (Phase 7)
│   ├── knowledge.py     # RAG knowledge assistant (Phase 8)
│   └── admin.py         # Admin configuration (Phase 9)
├── config/
│   └── settings.py      # Pydantic Settings with nested config classes
├── db/
│   └── session.py       # Async SQLAlchemy session management
├── models/              # SQLAlchemy 2.0 models
│   ├── base.py          # BaseModel with UUID, timestamps
│   ├── case.py          # Case (groups documents for a property)
│   ├── document.py      # Document with OCR status
│   ├── extracted_record.py  # Extracted fields + confidences
│   ├── flag.py          # Red flags from matching rules
│   ├── rule_result.py   # Rule evaluation results
│   ├── knowledge_doc.py # RAG knowledge base documents
│   └── audit_log.py     # Audit trail
├── schemas/             # Pydantic request/response schemas
├── services/            # Business logic
│   ├── ocr/             # OCR backends (pluggable)
│   │   ├── base.py      # Abstract OCRBackend interface
│   │   ├── vision_llm.py    # GPT-4o Vision
│   │   ├── paddleocr_backend.py
│   │   ├── tesseract_backend.py
│   │   ├── processor.py     # Image preprocessing pipeline
│   │   └── service.py       # Orchestrates OCR with fallbacks
│   ├── rag/             # RAG knowledge assistant
│   │   ├── vector_store.py  # ChromaDB wrapper
│   │   └── service.py       # Query + retrieval
│   ├── preprocessing/   # Image enhancement
│   ├── extraction/      # Document classification + field extraction
│   │   ├── classifier.py    # Doc type classification
│   │   ├── field_extractor.py  # Structured field extraction
│   │   └── service.py       # Orchestrates extraction
│   └── normalization/   # Field normalization (Phase 5)
│       ├── urdu_digits.py   # Urdu/Arabic-Indic → ASCII digits
│       ├── names.py         # Name normalization + fuzzy matching
│       ├── area.py          # Unit conversion to sqm
│       ├── dates.py         # Date parsing to ISO 8601
│       ├── plot_khasra.py   # Plot/khasra/khata/khewat normalization
│       └── service.py       # Orchestrates all normalizers
└── core/
    └── logging.py       # Loguru configuration
```

### Key Design Patterns

1. **Pluggable OCR Backends**: All OCR implements `OCRBackend` interface. `OCRService` tries primary then fallbacks.
2. **Service Layer**: Business logic in `services/`, thin API layer in `api/v1/`.
3. **Async Throughout**: FastAPI + async SQLAlchemy + async OCR.
4. **Configuration-Driven**: All thresholds, units, rules in `settings.py` (env-overridable).
5. **Normalization Pipeline**: Extract → Normalize (Urdu digits → names → area → dates → plot IDs) → Compare.

## Important Files to Know

| File | Purpose |
|------|---------|
| `app/config/settings.py` | All configuration (OCR, RAG, matching rules, units, security) |
| `app/services/normalization/service.py` | Main normalization orchestrator (FR-NM-1 to FR-NM-5) |
| `app/services/extraction/service.py` | Field extraction orchestrator |
| `app/services/ocr/service.py` | OCR with fallback chain |
| `app/models/extracted_record.py` | Stores extracted + normalized fields with confidences |
| `app/api/v1/extraction.py` | Extraction endpoints |
| `tests/unit/test_normalization.py` | Normalization test patterns |

## Development Phases Status

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | Foundation & Infrastructure | ✅ Done |
| 2 | Upload & Case Management | ✅ Done |
| 3 | Preprocessing & OCR | ✅ Done |
| 4 | Classification & Extraction | ✅ Done |
| 5 | Normalization | ✅ Done |
| 6 | Cross-Document Matching | 🔄 Next |
| 7 | Report Generation | ⏳ Pending |
| 8 | RAG Knowledge Assistant | ⏳ Pending |
| 9 | Admin & Configuration | ⏳ Pending |

## Normalization Details (Phase 5 - Current Focus)

The normalization service handles 5 functional requirements:

- **FR-NM-1**: Urdu digits → ASCII (`urdu_digits.py`)
- **FR-NM-2**: Name normalization (honorifics, fuzzy matching) (`names.py`)
- **FR-NM-3**: Area unit conversion to sqm (`area.py`)
- **FR-NM-4**: Date parsing to ISO 8601 (`dates.py`)
- **FR-NM-5**: Plot/khasra/khata/khewat normalization (`plot_khasra.py`)

Key entry point: `NormalizationService.normalize_record(doc_id, doc_type, fields, confidences)`

## Testing Patterns

- Unit tests in `tests/unit/` use in-memory SQLite
- Integration tests in `tests/integration/` use FastAPI TestClient
- Fixtures in `tests/conftest.py` provide `db_session` and `client`
- Override settings for tests via `override_settings` fixture

## Configuration (.env)

Key environment variables (see `.env.example`):
- `DATABASE__URL` - PostgreSQL connection
- `OCR__VISION_LLM_API_KEY` - OpenAI API key for GPT-4o
- `RAG__LLM_API_KEY` - OpenAI API key for embeddings/chat
- `SECURITY__SECRET_KEY` - JWT secret (32+ chars)
- `STORAGE__UPLOAD_DIR` - File upload path

## Business Rules (Configurable)

11 red flag rules (BR-01 to BR-11) in `settings.business_rules`:
- Owner name mismatch (BR-01, BR-02)
- Area discrepancy (BR-03, BR-05)
- Encumbrance conflicts (BR-04, BR-06)
- Date ordering (BR-07)
- Document type conflicts (BR-08, BR-09)
- Plot/khasra mismatch (BR-10)
- Low confidence extraction (BR-11)

All thresholds/severities configurable without code changes.

## Common Tasks

### Adding a New Normalization Rule
1. Create `app/services/normalization/new_rule.py` with converter class
2. Add field sets to `NormalizationService` (e.g., `NEW_FIELDS = {...}`)
3. Add `_normalize_field` branch in `service.py`
4. Add tests in `tests/unit/test_normalization.py`

### Adding a New OCR Backend
1. Implement `OCRBackend` interface in `app/services/ocr/new_backend.py`
2. Register in `OCRService.__init__` fallback chain
3. Add config in `settings.py` under `OCRSettings`

### Adding a New API Endpoint
1. Add Pydantic schemas in `app/schemas/`
2. Add endpoint in `app/api/v1/<domain>.py`
3. Add router include in `app/api/__init__.py` if new domain
4. Add integration test in `tests/integration/`

## Debugging Tips

- Check logs: `docker-compose logs -f api` or uvicorn console output
- Health check: `GET /health` shows DB and vector store status
- API docs: `GET /docs` (when `DEBUG=true`)
- Test OCR: `POST /api/v1/extraction/{doc_id}/extract` with `backend` param

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `alembic` fails | Ensure PostgreSQL running, check `DATABASE__URL` |
| OCR fails | Check API keys, try `fallback_backends` in settings |
| Import errors | Run `pip install -e .` from project root |
| Test DB errors | Tests use SQLite; ensure `aiosqlite` installed |
| Vector store errors | Check `RAG__VECTOR_STORE_PATH` writable |

## Git Workflow

- Main branch: `main`
- Feature branches: `feature/<description>`
- Commit message format: conventional commits
- PR required for merging to main