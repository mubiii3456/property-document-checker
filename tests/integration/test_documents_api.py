"""Integration tests for Documents API (Phase 2)."""
import pytest
import io
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import get_db
from app.models.case import Case, CaseStatus
from app.models.document import Document, DocumentType, DocumentStatus
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Test client
client = TestClient(app)


def create_test_case(db: AsyncSession, case_id: str = "TEST-001") -> Case:
    """Helper to create a test case."""
    case = Case(case_id=case_id, society="DHA", status=CaseStatus.DRAFT)
    db.add(case)
    return case


class TestDocumentUpload:
    """Tests for document upload endpoint."""

    def test_upload_pdf_success(self):
        """Test successful PDF upload (FR-UP-2)."""
        # First create a case via API
        response = client.post("/api/v1/cases", json={"case_id": "TEST-001", "society": "DHA"})
        assert response.status_code == 201

        # Create a fake PDF file
        pdf_content = b"%PDF-1.4\nfake pdf content"
        files = {"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-001"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 201

        result = response.json()
        assert result["case_id"] == "TEST-001"
        assert result["original_filename"] == "test.pdf"
        assert result["mime_type"] == "application/pdf"
        assert result["doc_type"] == "unknown"  # default
        assert result["status"] == "queued"
        assert "doc_id" in result

    def test_upload_jpg_success(self):
        """Test successful JPG upload."""
        response = client.post("/api/v1/cases", json={"case_id": "TEST-002", "society": "DHA"})
        assert response.status_code == 201

        jpg_content = b"\xff\xd8\xff\xe0fake jpg content"
        files = {"file": ("test.jpg", io.BytesIO(jpg_content), "image/jpeg")}
        data = {"case_id": "TEST-002"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 201

        result = response.json()
        assert result["mime_type"] == "image/jpeg"

    def test_upload_png_success(self):
        """Test successful PNG upload."""
        response = client.post("/api/v1/cases", json={"case_id": "TEST-003", "society": "DHA"})
        assert response.status_code == 201

        png_content = b"\x89PNG\r\n\x1a\nfake png content"
        files = {"file": ("test.png", io.BytesIO(png_content), "image/png")}
        data = {"case_id": "TEST-003"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 201

        result = response.json()
        assert result["mime_type"] == "image/png"

    def test_upload_with_doc_type(self):
        """Test upload with document type label (FR-UP-4)."""
        client.post("/api/v1/cases", json={"case_id": "TEST-004", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("sale_deed.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-004", "doc_type": "sale_deed"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 201

        result = response.json()
        assert result["doc_type"] == "sale_deed"

    def test_upload_rejects_unsupported_type(self):
        """Test rejection of unsupported file type (FR-UP-3)."""
        client.post("/api/v1/cases", json={"case_id": "TEST-005", "society": "DHA"})

        txt_content = b"plain text"
        files = {"file": ("test.txt", io.BytesIO(txt_content), "text/plain")}
        data = {"case_id": "TEST-005"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 400
        assert "Unsupported file type" in response.json()["detail"]

    def test_upload_rejects_wrong_extension(self):
        """Test rejection when extension doesn't match content type."""
        client.post("/api/v1/cases", json={"case_id": "TEST-006", "society": "DHA"})

        # PDF content with .jpg extension
        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("test.jpg", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-006"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 400

    def test_upload_rejects_large_file(self):
        """Test rejection of file exceeding 10MB (FR-UP-2)."""
        client.post("/api/v1/cases", json={"case_id": "TEST-007", "society": "DHA"})

        # Create content larger than 10MB
        large_content = b"x" * (11 * 1024 * 1024)
        files = {"file": ("large.pdf", io.BytesIO(large_content), "application/pdf")}
        data = {"case_id": "TEST-007"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 413
        assert "exceeds" in response.json()["detail"]

    def test_upload_rejects_nonexistent_case(self):
        """Test upload to non-existent case."""
        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "NONEXISTENT"}

        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 404

    def test_upload_enforces_max_files_per_case(self):
        """Test max 10 files per case limit (FR-UP-2)."""
        client.post("/api/v1/cases", json={"case_id": "TEST-008", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"

        # Upload 10 files successfully
        for i in range(10):
            files = {"file": (f"test{i}.pdf", io.BytesIO(pdf_content), "application/pdf")}
            data = {"case_id": "TEST-008"}
            response = client.post("/api/v1/documents/upload", files=files, data=data)
            assert response.status_code == 201

        # 11th file should fail
        files = {"file": ("test11.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-008"}
        response = client.post("/api/v1/documents/upload", files=files, data=data)
        assert response.status_code == 400
        assert "Maximum 10 files" in response.json()["detail"]


class TestDocumentListing:
    """Tests for document listing endpoints."""

    def test_list_documents_by_case(self):
        """Test listing documents for a case."""
        client.post("/api/v1/cases", json={"case_id": "TEST-009", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        for i in range(3):
            files = {"file": (f"doc{i}.pdf", io.BytesIO(pdf_content), "application/pdf")}
            data = {"case_id": "TEST-009"}
            client.post("/api/v1/documents/upload", files=files, data=data)

        response = client.get("/api/v1/documents?case_id=TEST-009")
        assert response.status_code == 200

        result = response.json()
        assert result["total"] == 3
        assert len(result["documents"]) == 3

    def test_list_documents_with_filters(self):
        """Test listing with status and type filters."""
        client.post("/api/v1/cases", json={"case_id": "TEST-010", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("sale.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-010", "doc_type": "sale_deed"}
        client.post("/api/v1/documents/upload", files=files, data=data)

        response = client.get("/api/v1/documents?case_id=TEST-010&doc_type=sale_deed")
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 1
        assert result["documents"][0]["doc_type"] == "sale_deed"

    def test_get_document_by_id(self):
        """Test getting a specific document."""
        client.post("/api/v1/cases", json={"case_id": "TEST-011", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-011"}
        upload_resp = client.post("/api/v1/documents/upload", files=files, data=data)
        doc_id = upload_resp.json()["doc_id"]

        response = client.get(f"/api/v1/documents/{doc_id}")
        assert response.status_code == 200
        assert response.json()["doc_id"] == doc_id

    def test_get_nonexistent_document(self):
        """Test getting non-existent document."""
        response = client.get("/api/v1/documents/NONEXISTENT")
        assert response.status_code == 404


class TestDocumentDeletion:
    """Tests for document deletion."""

    def test_delete_document(self):
        """Test deleting a document (FR-UP-5 partial)."""
        client.post("/api/v1/cases", json={"case_id": "TEST-012", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        files = {"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
        data = {"case_id": "TEST-012"}
        upload_resp = client.post("/api/v1/documents/upload", files=files, data=data)
        doc_id = upload_resp.json()["doc_id"]

        response = client.delete(f"/api/v1/documents/{doc_id}")
        assert response.status_code == 204

        # Verify it's gone
        get_resp = client.get(f"/api/v1/documents/{doc_id}")
        assert get_resp.status_code == 404

    def test_delete_nonexistent_document(self):
        """Test deleting non-existent document."""
        response = client.delete("/api/v1/documents/NONEXISTENT")
        assert response.status_code == 404


class TestCaseDeletion:
    """Tests for case deletion with cascade (FR-UP-5)."""

    def test_delete_case_cascades_to_documents(self):
        """Test deleting case removes all its documents."""
        client.post("/api/v1/cases", json={"case_id": "TEST-013", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        for i in range(3):
            files = {"file": (f"doc{i}.pdf", io.BytesIO(pdf_content), "application/pdf")}
            data = {"case_id": "TEST-013"}
            client.post("/api/v1/documents/upload", files=files, data=data)

        # Verify documents exist
        list_resp = client.get("/api/v1/documents?case_id=TEST-013")
        assert list_resp.json()["total"] == 3

        # Delete case
        response = client.delete("/api/v1/cases/TEST-013")
        assert response.status_code == 204

        # Verify case is gone
        case_resp = client.get("/api/v1/cases/TEST-013")
        assert case_resp.status_code == 404

        # Verify documents are gone
        list_resp = client.get("/api/v1/documents?case_id=TEST-013")
        assert list_resp.json()["total"] == 0


class TestDocumentStatus:
    """Tests for document processing status (FR-UP-6)."""

    def test_get_case_documents_status(self):
        """Test getting processing status for all documents in a case."""
        client.post("/api/v1/cases", json={"case_id": "TEST-014", "society": "DHA"})

        pdf_content = b"%PDF-1.4\nfake pdf"
        for i in range(2):
            files = {"file": (f"doc{i}.pdf", io.BytesIO(pdf_content), "application/pdf")}
            data = {"case_id": "TEST-014"}
            client.post("/api/v1/documents/upload", files=files, data=data)

        response = client.get("/api/v1/documents/case/TEST-014/status")
        assert response.status_code == 200

        documents = response.json()
        assert len(documents) == 2
        for doc in documents:
            assert doc["status"] in ["queued", "processing", "done", "failed"]

    def test_get_status_nonexistent_case(self):
        """Test status for non-existent case."""
        response = client.get("/api/v1/documents/case/NONEXISTENT/status")
        assert response.status_code == 404


if __name__ == "__main__":
    pytest.main([__file__, "-v"])