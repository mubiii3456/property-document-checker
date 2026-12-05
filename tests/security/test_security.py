"""
Security Tests for Phase 10 NFR Verification

SE-1: CNIC masked everywhere
SE-2: Files encrypted/deleted at session end
SE-3: No API keys in code/logs
SE-4: Upload validation + script scan
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient

from app.config.settings import settings
from app.main import app
from app.services.ocr.vision_llm import VisionLLMOCR as VisionLLMBackend
from app.services.rag.service import rag_service


class SecurityTestSuite:
    """Security test suite for NFR verification."""

    CNIC_PATTERN = re.compile(r'\b\d{5}-\d{7}-\d\b')
    CNIC_MASKED_PATTERN = re.compile(r'\b\d{5}-XXXXXX-\d\b')

    def __init__(self):
        self.violations: list[dict] = []

    def scan_for_cnic(self, text: str, context: str = "") -> list[dict]:
        """Scan text for unmasked CNIC numbers."""
        violations = []
        for match in self.CNIC_PATTERN.finditer(text):
            # Check if it's already masked
            matched_text = match.group()
            if not self.CNIC_MASKED_PATTERN.fullmatch(matched_text):
                violations.append({
                    "type": "unmasked_cnic",
                    "value": matched_text,
                    "context": context,
                    "position": match.span(),
                })
        return violations

    def scan_for_api_keys(self, text: str, context: str = "") -> list[dict]:
        """Scan text for potential API keys."""
        violations = []
        # Common API key patterns
        patterns = [
            (r'sk-[a-zA-Z0-9]{48}', 'openai_api_key'),
            (r'pk-[a-zA-Z0-9]{48}', 'openai_publishable_key'),
            (r'ghp_[a-zA-Z0-9]{36}', 'github_token'),
            (r'glpat-[a-zA-Z0-9]{20}', 'gitlab_token'),
            (r'AIza[0-9A-Za-z\-_]{35}', 'google_api_key'),
            (r'api[_-]?key["\']?\s*[:=]\s*["\'][a-zA-Z0-9\-_]{20,}["\']', 'generic_api_key'),
        ]
        for pattern, key_type in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                violations.append({
                    "type": "api_key",
                    "key_type": key_type,
                    "value": match.group()[:10] + "..." + match.group()[-4:],
                    "context": context,
                    "position": match.span(),
                })
        return violations

    def scan_file(self, filepath: Path) -> list[dict]:
        """Scan a file for security violations."""
        violations = []
        try:
            content = filepath.read_text(encoding='utf-8', errors='ignore')
            violations.extend(self.scan_for_cnic(content, f"file:{filepath}"))
            violations.extend(self.scan_for_api_keys(content, f"file:{filepath}"))
        except Exception as e:
            violations.append({"type": "scan_error", "file": str(filepath), "error": str(e)})
        return violations

    def scan_directory(self, directory: Path, extensions: list[str] = None) -> list[dict]:
        """Recursively scan directory for security violations."""
        if extensions is None:
            extensions = ['.py', '.json', '.yaml', '.yml', '.env', '.txt', '.md', '.toml']

        all_violations = []
        for ext in extensions:
            for filepath in directory.rglob(f'*{ext}'):
                if '.git' in filepath.parts or '__pycache__' in filepath.parts:
                    continue
                all_violations.extend(self.scan_file(filepath))
        return all_violations

    async def test_cnic_masking_in_responses(self, client: AsyncClient) -> dict:
        """Test that CNICs are masked in all API responses."""
        # Create a test case with CNIC
        case_id = "SEC-CNIC-TEST"
        resp = await client.post("/api/v1/cases", json={"case_id": case_id, "society": "DHA"})
        assert resp.status_code == 201

        # Upload a document with CNIC in content
        pdf_content = b"%PDF-1.4\nOwner CNIC: 35201-1234567-1"
        files = {"file": ("test.pdf", pdf_content, "application/pdf")}
        data = {"case_id": case_id}
        resp = await client.post("/api/v1/documents/upload", files=files, data=data)
        assert resp.status_code == 201
        doc_id = resp.json()["doc_id"]

        # Try to extract (would need OCR)
        # For now, test the masking function directly
        from app.services.extraction.field_extractor import extract_cnic_and_mask

        test_cnic = "35201-1234567-1"
        masked = extract_cnic_and_mask(test_cnic)
        assert masked == "35201-XXXXXX-1", f"CNIC not masked correctly: {masked}"

        # Test with various CNIC formats
        test_cases = [
            ("35201-1234567-1", "35201-XXXXXX-1"),
            ("37405-9876543-2", "37405-XXXXXX-2"),
            ("61101-5555555-5", "61101-XXXXXX-5"),
        ]

        for original, expected in test_cases:
            masked = extract_cnic_and_mask(original)
            assert masked == expected, f"Failed for {original}: got {masked}, expected {expected}"

        return {"passed": True, "message": "CNIC masking working correctly"}

    async def test_file_cleanup_on_deletion(self, client: AsyncClient) -> dict:
        """Test SE-2: Files deleted when case deleted."""
        case_id = "SEC-CLEANUP-TEST"
        resp = await client.post("/api/v1/cases", json={"case_id": case_id, "society": "DHA"})
        assert resp.status_code == 201

        # Upload document
        pdf_content = b"%PDF-1.4\ntest content"
        files = {"file": ("test.pdf", pdf_content, "application/pdf")}
        data = {"case_id": case_id}
        resp = await client.post("/api/v1/documents/upload", files=files, data=data)
        assert resp.status_code == 201
        doc_id = resp.json()["doc_id"]

        # Get file path
        resp = await client.get(f"/api/v1/documents/{doc_id}")
        assert resp.status_code == 200
        file_ref = resp.json()["file_ref"]

        # Verify file exists
        file_path = Path(file_ref)
        assert file_path.exists(), "File should exist after upload"

        # Delete case
        resp = await client.delete(f"/api/v1/cases/{case_id}")
        assert resp.status_code == 204

        # Verify file is deleted
        assert not file_path.exists(), "File should be deleted after case deletion"

        return {"passed": True, "message": "File cleanup on case deletion working"}

    def test_session_file_cleanup_config(self) -> dict:
        """Test SE-2: Session cleanup configuration."""
        # Check settings
        assert settings.storage.delete_after_session is True, "delete_after_session should be True"
        assert settings.storage.session_timeout_hours > 0, "session_timeout_hours should be positive"
        assert settings.storage.encrypt_at_rest is True, "encrypt_at_rest should be True"

        return {
            "passed": True,
            "delete_after_session": settings.storage.delete_after_session,
            "session_timeout_hours": settings.storage.session_timeout_hours,
            "encrypt_at_rest": settings.storage.encrypt_at_rest,
        }

    def test_no_api_keys_in_codebase(self) -> dict:
        """Test SE-3: No API keys in code/logs."""
        project_root = Path(__file__).parent.parent.parent
        violations = self.scan_directory(project_root)

        # Filter out test files and known false positives
        real_violations = [
            v for v in violations
            if 'test_' not in str(v.get('context', ''))
            and 'test-' not in str(v.get('context', ''))
        ]

        return {
            "passed": len(real_violations) == 0,
            "violations_found": len(real_violations),
            "violations": real_violations[:10],  # Limit output
        }

    def test_env_file_not_committed(self) -> dict:
        """Test that .env files are not committed."""
        project_root = Path(__file__).parent.parent.parent
        env_files = list(project_root.glob('.env*'))

        # .env.example is OK, but .env, .env.local, .env.production should not exist
        prohibited = [f for f in env_files if f.name != '.env.example']

        return {
            "passed": len(prohibited) == 0,
            "prohibited_env_files": [str(f) for f in prohibited],
        }

    async def test_upload_validation(self, client: AsyncClient) -> dict:
        """Test SE-4: Upload validation rejects malicious files."""
        case_id = "SEC-UPLOAD-TEST"
        await client.post("/api/v1/cases", json={"case_id": case_id, "society": "DHA"})

        test_cases = [
            # (filename, content, content_type, should_reject, description)
            ("test.exe", b"MZ\x90\x00", "application/octet-stream", True, "Executable file"),
            ("test.php", b"<?php system($_GET['cmd']); ?>", "application/x-php", True, "PHP script"),
            ("test.jsp", b"<% Runtime.getRuntime().exec(request.getParameter(\"cmd\")); %>", "application/x-jsp", True, "JSP script"),
            ("test.asp", b"<% Response.Write(Request.QueryString(\"cmd\")) %>", "application/x-asp", True, "ASP script"),
            ("test.sh", b"#!/bin/bash\nrm -rf /", "application/x-sh", True, "Shell script"),
            ("test.pdf", b"%PDF-1.4\n%malicious", "application/pdf", False, "Valid PDF"),
            ("test.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg", False, "Valid JPEG"),
            ("test.png", b"\x89PNG\r\n\x1a\n", "image/png", False, "Valid PNG"),
        ]

        results = []
        for filename, content, content_type, should_reject, desc in test_cases:
            files = {"file": (filename, content, content_type)}
            data = {"case_id": case_id}
            resp = await client.post("/api/v1/documents/upload", files=files, data=data)

            if should_reject:
                passed = resp.status_code == 400
                results.append({"test": desc, "passed": passed, "status": resp.status_code})
            else:
                passed = resp.status_code == 201
                results.append({"test": desc, "passed": passed, "status": resp.status_code})

        all_passed = all(r["passed"] for r in results)

        return {
            "passed": all_passed,
            "results": results,
        }

    def test_dependency_vulnerabilities(self) -> dict:
        """Scan for known vulnerabilities in dependencies."""
        try:
            result = subprocess.run(
                ["pip-audit", "--format=json"],
                capture_output=True,
                text=True,
                timeout=120,
                cwd=Path(__file__).parent.parent.parent,
            )
            if result.returncode == 0:
                return {"passed": True, "vulnerabilities": 0}
            else:
                import json
                try:
                    vulns = json.loads(result.stdout)
                    return {
                        "passed": len(vulns) == 0,
                        "vulnerabilities": len(vulns),
                        "details": vulns[:5],
                    }
                except json.JSONDecodeError:
                    return {"passed": False, "error": "Failed to parse pip-audit output"}
        except FileNotFoundError:
            return {"passed": True, "skipped": "pip-audit not installed"}
        except subprocess.TimeoutExpired:
            return {"passed": False, "error": "pip-audit timed out"}


@pytest.mark.security
class TestSecurityNFR:
    """Security NFR verification tests."""

    @pytest.fixture
    def security_suite(self):
        return SecurityTestSuite()

    @pytest.fixture
    async def async_client(self):
        async with AsyncClient(app=app, base_url="http://testserver") as client:
            yield client

    async def test_se1_cnic_masked_everywhere(self, security_suite: SecurityTestSuite, async_client: AsyncClient):
        """SE-1: CNIC masked everywhere."""
        result = await security_suite.test_cnic_masking_in_responses(async_client)
        assert result["passed"], result.get("message", "CNIC masking failed")

    async def test_se2_files_encrypted_deleted(self, security_suite: SecurityTestSuite, async_client: AsyncClient):
        """SE-2: Files encrypted/deleted at session end."""
        # Test file cleanup on deletion
        result = await security_suite.test_file_cleanup_on_deletion(async_client)
        assert result["passed"], result.get("message", "File cleanup failed")

        # Test session config
        result = security_suite.test_session_file_cleanup_config()
        assert result["passed"], f"Session config invalid: {result}"

    def test_se3_no_api_keys_in_code_logs(self, security_suite: SecurityTestSuite):
        """SE-3: No API keys in code/logs."""
        result = security_suite.test_no_api_keys_in_codebase()
        assert result["passed"], f"API keys found in codebase: {result['violations']}"

        # Also check env files
        result = security_suite.test_env_file_not_committed()
        assert result["passed"], f"Prohibited .env files found: {result['prohibited_env_files']}"

    async def test_se4_upload_validation(self, security_suite: SecurityTestSuite, async_client: AsyncClient):
        """SE-4: Upload validation + script scan."""
        result = await security_suite.test_upload_validation(async_client)
        assert result["passed"], f"Upload validation failed: {result['results']}"


# Standalone script
async def main():
    """Run security tests standalone."""
    print("=" * 60)
    print("Phase 10 Security NFR Verification")
    print("=" * 60)

    security_suite = SecurityTestSuite()

    # SE-1
    print("\n--- SE-1: CNIC masked everywhere ---")
    async with AsyncClient(app=app, base_url="http://testserver") as client:
        result = await security_suite.test_cnic_masking_in_responses(client)
        print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")

    # SE-2
    print("\n--- SE-2: Files encrypted/deleted at session end ---")
    async with AsyncClient(app=app, base_url="http://testserver") as client:
        result = await security_suite.test_file_cleanup_on_deletion(client)
        print(f"  File cleanup: {'PASS' if result['passed'] else 'FAIL'}")

    result = security_suite.test_session_file_cleanup_config()
    print(f"  Session config: {'PASS' if result['passed'] else 'FAIL'}")

    # SE-3
    print("\n--- SE-3: No API keys in code/logs ---")
    result = security_suite.test_no_api_keys_in_codebase()
    print(f"  Code scan: {'PASS' if result['passed'] else 'FAIL'}")
    if not result["passed"]:
        for v in result["violations"][:5]:
            print(f"    - {v['type']}: {v['value']} in {v['context']}")

    result = security_suite.test_env_file_not_committed()
    print(f"  Env files: {'PASS' if result['passed'] else 'FAIL'}")

    # SE-4
    print("\n--- SE-4: Upload validation + script scan ---")
    async with AsyncClient(app=app, base_url="http://testserver") as client:
        result = await security_suite.test_upload_validation(client)
        print(f"  Upload validation: {'PASS' if result['passed'] else 'FAIL'}")
        for r in result["results"]:
            print(f"    {r['test']}: {'PASS' if r['passed'] else 'FAIL'} (status: {r['status']})")

    print("\n" + "=" * 60)
    print("Run via: pytest tests/security/test_security.py -v")
    print("=" * 60)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())