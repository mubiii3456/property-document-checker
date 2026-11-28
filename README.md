# Property Document Checker (PDC)

A web application for extracting data from property documents, comparing them across documents, and reporting inconsistencies with evidence.

## Features

- **Document Upload**: Support for PDF, JPG, PNG (up to 10MB each, 10 files per case)
- **OCR Extraction**: Multi-backend OCR (Vision LLM, PaddleOCR, Tesseract) with Urdu+English support
- **Field Extraction**: Structured field extraction with confidence scores
- **Cross-Document Matching**: Compare owner names, plot numbers, areas, encumbrances, dates
- **Red Flag Reports**: Severity-categorized flags with evidence and suggested next steps
- **RAG Knowledge Assistant**: Explain property terms and flags with citations
- **Admin Configuration**: Rule thresholds, unit conversions, severity levels without code changes

## Tech Stack

- **Backend**: FastAPI, Python 3.11+, PostgreSQL, SQLAlchemy 2.0
- **OCR**: Vision LLM (GPT-4o), PaddleOCR, Tesseract
- **Vector Store**: ChromaDB with BGE-M3 embeddings
- **Frontend**: React/Vue (to be implemented)
- **Deployment**: Docker, Docker Compose

## Quick Start

### Prerequisites

- Docker and Docker Compose
- OpenAI API key (for Vision LLM and embeddings)

### Development Setup

```bash
# Clone repository
git clone https://github.com/mubiii3456/property-document-checker.git
cd property-document-checker

# Copy environment file
cp .env.example .env
# Edit .env with your API keys

# Start services
docker-compose up -d

# Access API
open http://localhost:8000/docs
```

### Manual Setup (without Docker)

```bash
# Install dependencies
pip install -e .

# Start PostgreSQL (separately)
# Configure .env with database connection

# Initialize database
python -c "import asyncio; from app.db.session import init_db; asyncio.run(init_db())"

# Run server
uvicorn app.main:app --reload
```

## Project Structure

```
property-document-checker/
├── app/
│   ├── api/              # API endpoints (v1)
│   ├── config/           # Configuration management
│   ├── db/               # Database session & models
│   ├── models/           # SQLAlchemy models
│   ├── schemas/          # Pydantic schemas
│   ├── services/         # Business logic services
│   │   └── ocr/          # OCR backends (pluggable)
│   └── main.py           # FastAPI app entry point
├── tests/                # Unit & integration tests
├── data/                 # Uploads, vector store (gitignored)
├── docs/                 # Documentation
├── scripts/              # Utility scripts
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

## API Endpoints

### Cases
- `POST /api/v1/cases` - Create case
- `GET /api/v1/cases` - List cases
- `GET /api/v1/cases/{case_id}` - Get case
- `PATCH /api/v1/cases/{case_id}` - Update case
- `DELETE /api/v1/cases/{case_id}` - Delete case

### Documents (Phase 2)
- `POST /api/v1/documents` - Upload document
- `GET /api/v1/documents/{doc_id}` - Get document
- `DELETE /api/v1/documents/{doc_id}` - Delete document

### Extraction (Phase 3/4)
- `POST /api/v1/extraction/{doc_id}/extract` - Extract fields
- `GET /api/v1/extraction/{doc_id}/fields` - Get fields
- `PATCH /api/v1/extraction/{doc_id}/fields` - Correct fields

### Matching (Phase 6)
- `POST /api/v1/matching/{case_id}/run` - Run matching
- `GET /api/v1/matching/{case_id}/flags` - Get flags
- `GET /api/v1/matching/{case_id}/rule-results` - Get rule results

### Reports (Phase 7)
- `POST /api/v1/reports/{case_id}/generate` - Generate report
- `GET /api/v1/reports/{case_id}/report` - Get report
- `GET /api/v1/reports/{case_id}/export` - Export report

### Knowledge (Phase 8)
- `POST /api/v1/knowledge/ask` - Ask question
- `POST /api/v1/knowledge/explain/{flag_id}` - Explain flag
- `POST /api/v1/knowledge/documents` - Add KB document

### Admin (Phase 9)
- `GET /api/v1/admin/config` - Get config
- `PATCH /api/v1/admin/config` - Update config
- `GET /api/v1/admin/logs` - Get audit logs
- `POST /api/v1/admin/reindex` - Reindex KB

## Configuration

All configuration is in `.env` (see `.env.example`). Key settings:

- **OCR Backends**: Primary + fallbacks, confidence threshold
- **Unit Conversion**: Marla/Kanal to sq ft (region-specific)
- **Business Rules**: 11 red flag rules (BR-01 to BR-11) with severity
- **RAG**: Embedding model, similarity threshold, top-k
- **Security**: CNIC masking, file encryption, session timeout

## Development Phases

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | Foundation & Infrastructure | ✅ In Progress |
| 2 | Upload & Case Management | ⏳ Pending |
| 3 | Preprocessing & OCR | ⏳ Pending |
| 4 | Classification & Extraction | ⏳ Pending |
| 5 | Normalization | ⏳ Pending |
| 6 | Cross-Document Matching | ⏳ Pending |
| 7 | Report Generation | ⏳ Pending |
| 8 | RAG Knowledge Assistant | ⏳ Pending |
| 9 | Admin & Configuration | ⏳ Pending |
| 10 | NFR & QA | ⏳ Pending |
| 11 | Test Data & Acceptance | ⏳ Pending |
| 12 | UI Implementation | ⏳ Pending |
| 13 | Deployment & Docs | ⏳ Pending |

## License

MIT License - see LICENSE file for details.