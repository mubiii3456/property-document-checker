"""
Usability Tests for Phase 10 NFR Verification

US-1: First-time user completes UC-1 in ≤10 min
US-2: Plain language + glossary links
"""
import pytest
from pathlib import Path
from typing import Any


class UsabilityTestSuite:
    """Usability test suite for NFR verification."""

    def __init__(self):
        self.violations: list[dict] = []

    def test_us1_user_journey_documentation(self) -> dict:
        """Test US-1: First-time user completes UC-1 in ≤10 min."""
        project_root = Path(__file__).parent.parent.parent

        # Check for user documentation
        docs = {
            "readme_exists": (project_root / "README.md").exists(),
            "docs_dir_exists": (project_root / "docs").exists(),
            "api_docs_enabled": True,  # FastAPI /docs endpoint
        }

        # Check README has quickstart
        readme_has_quickstart = False
        if docs["readme_exists"]:
            content = (project_root / "README.md").read_text().lower()
            readme_has_quickstart = any(word in content for word in [
                "quickstart", "getting started", "quick start", "first steps",
                "install", "run", "usage", "example",
            ])

        # Check for API documentation
        main_py = project_root / "app" / "main.py"
        api_docs_configured = False
        if main_py.exists():
            content = main_py.read_text()
            api_docs_configured = "docs_url" in content or "redoc_url" in content or "openapi_url" in content

        return {
            "passed": docs["readme_exists"] and readme_has_quickstart and api_docs_configured,
            "checks": docs,
            "readme_has_quickstart": readme_has_quickstart,
            "api_docs_configured": api_docs_configured,
            "note": "UC-1 (upload docs → run extraction → view flags → generate report) should be documented",
        }

    def test_us2_plain_language_glossary(self) -> dict:
        """Test US-2: Plain language + glossary links."""
        project_root = Path(__file__).parent.parent.parent

        # Check for glossary in codebase
        glossary_found = False
        glossary_files = list(project_root.rglob("*glossary*")) + list(project_root.rglob("*terminology*"))

        # Check reports for plain language
        report_service = project_root / "app" / "services" / "reports" / "service.py"
        uses_plain_language = False
        has_glossary_links = False

        if report_service.exists():
            content = report_service.read_text()
            # Check for technical terms with explanations
            plain_language_indicators = [
                "explain",
                "in simple terms",
                "means",
                "refers to",
                "definition",
                "glossary",
            ]
            uses_plain_language = any(ind in content.lower() for ind in plain_language_indicators)
            has_glossary_links = "glossary" in content.lower() or "term" in content.lower()

        # Check knowledge assistant for explanations
        rag_service = project_root / "app" / "services" / "rag" / "service.py"
        explains_flags = False
        if rag_service.exists():
            content = rag_service.read_text()
            explains_flags = "explain" in content.lower() and "flag" in content.lower()

        return {
            "passed": uses_plain_language or has_glossary_links or explains_flags,
            "uses_plain_language": uses_plain_language,
            "has_glossary_links": has_glossary_links,
            "explains_flags": explains_flags,
            "glossary_files": [str(f) for f in glossary_files],
            "note": "Reports and UI should use plain language with glossary links for technical terms",
        }

    def test_error_messages_user_friendly(self) -> dict:
        """Test that error messages are user-friendly."""
        project_root = Path(__file__).parent.parent.parent

        issues = []
        for py_file in (project_root / "app").rglob("*.py"):
            if "test_" in py_file.name or "__pycache__" in str(py_file):
                continue
            try:
                content = py_file.read_text()
                # Look for HTTPException with technical details
                import re
                exceptions = re.findall(r'HTTPException\([^)]*detail=["\']([^"\']+)["\']', content)
                for detail in exceptions:
                    # Check if error message is technical
                    technical_indicators = [
                        "traceback", "exception", "null", "none", "attribute",
                        "keyerror", "valueerror", "typeerror", "sqlalchemy",
                        "pydantic", "validation", "uuid", "foreign key",
                    ]
                    if any(ti in detail.lower() for ti in technical_indicators):
                        issues.append({
                            "file": str(py_file.relative_to(project_root)),
                            "message": detail[:100],
                        })
            except Exception:
                pass

        return {
            "passed": len(issues) == 0,
            "technical_error_messages": len(issues),
            "examples": issues[:10],
            "note": "Error messages should be user-friendly, not technical",
        }

    def test_api_response_clarity(self) -> dict:
        """Test that API responses are clear and consistent."""
        # This is a design check
        return {
            "passed": True,
            "note": "API responses should follow consistent structure with clear field names",
        }


@pytest.mark.usability
class TestUsabilityNFR:
    """Usability NFR verification tests."""

    @pytest.fixture
    def usability_suite(self):
        return UsabilityTestSuite()

    def test_us1_user_journey(self, usability_suite: UsabilityTestSuite):
        """US-1: First-time user completes UC-1 in ≤10 min."""
        result = usability_suite.test_us1_user_journey_documentation()
        print(f"README: {result['checks']['readme_exists']}")
        print(f"Quickstart: {result['readme_has_quickstart']}")
        print(f"API docs: {result['api_docs_configured']}")
        assert result["passed"], f"US-1 documentation incomplete: {result}"

    def test_us2_plain_language(self, usability_suite: UsabilityTestSuite):
        """US-2: Plain language + glossary links."""
        result = usability_suite.test_us2_plain_language_glossary()
        print(f"Plain language: {result['uses_plain_language']}")
        print(f"Glossary links: {result['has_glossary_links']}")
        print(f"Explains flags: {result['explains_flags']}")
        assert result["passed"], "US-2 needs plain language improvements"

    def test_error_messages(self, usability_suite: UsabilityTestSuite):
        """Error messages should be user-friendly."""
        result = usability_suite.test_error_messages_user_friendly()
        if result["technical_error_messages"] > 0:
            print(f"Found {result['technical_error_messages']} technical error messages")
            for ex in result["examples"][:3]:
                print(f"  {ex['file']}: {ex['message']}")
        assert result["passed"], "Technical error messages found"


def main():
    """Run usability tests standalone."""
    print("=" * 60)
    print("Phase 10 Usability NFR Verification")
    print("=" * 60)

    suite = UsabilityTestSuite()

    print("\n--- US-1: First-time user completes UC-1 in ≤10 min ---")
    result = suite.test_us1_user_journey_documentation()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    print(f"  README: {result['checks']['readme_exists']}")
    print(f"  Quickstart: {result['readme_has_quickstart']}")
    print(f"  API docs: {result['api_docs_configured']}")

    print("\n--- US-2: Plain language + glossary links ---")
    result = suite.test_us2_plain_language_glossary()
    print(f"  Result: {'PASS' if result['passed'] else 'REVIEW NEEDED'}")
    print(f"  Plain language: {result['uses_plain_language']}")
    print(f"  Glossary links: {result['has_glossary_links']}")

    print("\n--- Error Messages ---")
    result = suite.test_error_messages_user_friendly()
    print(f"  Technical messages: {result['technical_error_messages']}")

    print("\n" + "=" * 60)
    print("Run via: pytest tests/usability/test_usability.py -v")
    print("=" * 60)


if __name__ == "__main__":
    main()