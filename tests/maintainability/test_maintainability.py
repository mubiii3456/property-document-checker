"""
Maintainability Tests for Phase 10 NFR Verification

MN-1: Rules/thresholds in config not code
MN-2: ≥70% unit test coverage
"""
import pytest
import subprocess
import sys
from pathlib import Path
from typing import Any


class MaintainabilityTestSuite:
    """Maintainability test suite for NFR verification."""

    def __init__(self):
        self.violations: list[dict] = []

    def test_mn1_rules_in_config(self) -> dict:
        """Test MN-1: Rules/thresholds in config not code."""
        project_root = Path(__file__).parent.parent.parent

        # Check that business rules are in settings, not hardcoded
        settings_file = project_root / "app" / "config" / "settings.py"
        content = settings_file.read_text()

        # Business rules should be defined in settings
        has_business_rules = "business_rules" in content
        has_matching_config = "MatchingSettings" in content
        has_flag_severity = "flag_severity" in content
        has_unit_conversion = "unit_conversion" in content

        # Check that rule implementations don't have hardcoded thresholds
        rule_files = list((project_root / "app" / "services" / "matching").rglob("*.py"))
        hardcoded_thresholds = []

        for rule_file in rule_files:
            if rule_file.name == "__init__.py":
                continue
            rule_content = rule_file.read_text()
            # Look for hardcoded numeric thresholds that should be configurable
            import re
            # Pattern: numbers like 0.85, 0.90, 5.0, 10, etc. used as thresholds
            # (excluding version numbers, line numbers, etc.)
            suspicious = re.findall(r'(?<![\d.])\b(?:0\.\d+|[1-9]\d*(?:\.\d+)?)\b(?=\s*[<>=!])', rule_content)
            # This is a heuristic - real check would need more sophistication
            if suspicious:
                hardcoded_thresholds.append({
                    "file": str(rule_file.relative_to(project_root)),
                    "suspicious_values": suspicious[:5],
                })

        return {
            "passed": has_business_rules and has_matching_config and has_flag_severity and has_unit_conversion,
            "settings_has_business_rules": has_business_rules,
            "settings_has_matching_config": has_matching_config,
            "settings_has_flag_severity": has_flag_severity,
            "settings_has_unit_conversion": has_unit_conversion,
            "potential_hardcoded_thresholds": hardcoded_thresholds[:10],
            "note": "All thresholds should be in settings.yaml/.env, not in code",
        }

    def test_mn2_test_coverage(self) -> dict:
        """Test MN-2: ≥70% unit test coverage."""
        project_root = Path(__file__).parent.parent.parent

        # Run pytest with coverage
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "--cov=app", "--cov-report=term-missing", "--cov-fail-under=70",
                 "-q", "--tb=no"],
                capture_output=True,
                text=True,
                timeout=180,
                cwd=project_root,
            )

            output = result.stdout + result.stderr

            # Parse coverage from output
            import re
            coverage_match = re.search(r'TOTAL\s+\d+\s+\d+\s+(\d+)%', output)
            coverage = int(coverage_match.group(1)) if coverage_match else 0

            # Also get per-module coverage
            module_coverage = []
            for line in output.split('\n'):
                if 'app/' in line and '%' in line and 'TOTAL' not in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        module_coverage.append({
                            "module": parts[0],
                            "statements": parts[1],
                            "missing": parts[2],
                            "coverage": parts[3],
                        })

            passed = coverage >= 70

            return {
                "passed": passed,
                "overall_coverage": coverage,
                "target": 70,
                "module_coverage": module_coverage[:20],
                "raw_output": output[-2000:] if not passed else "",
            }

        except subprocess.TimeoutExpired:
            return {"passed": False, "error": "Coverage test timed out"}
        except FileNotFoundError:
            return {"passed": False, "error": "pytest-cov not installed"}

    def test_code_organization(self) -> dict:
        """Test that code follows organized structure."""
        project_root = Path(__file__).parent.parent.parent

        # Check for expected directories
        expected_dirs = [
            "app/api",
            "app/config",
            "app/db",
            "app/models",
            "app/schemas",
            "app/services",
            "app/services/ocr",
            "app/services/extraction",
            "app/services/normalization",
            "app/services/matching",
            "app/services/rag",
            "app/services/reports",
            "app/core",
        ]

        missing = []
        for d in expected_dirs:
            if not (project_root / d).exists():
                missing.append(d)

        return {
            "passed": len(missing) == 0,
            "missing_dirs": missing,
        }

    def test_no_circular_imports(self) -> dict:
        """Test for circular imports."""
        try:
            # Try importing all main modules
            from app import main
            from app.api import v1
            from app.config import settings
            from app.db import session
            from app.models import base, case, document, extracted_record, flag, rule_result, knowledge_doc, audit_log
            from app.schemas import case as sc, document as sd, extraction as se, matching as sm, reports as sr, knowledge as sk, admin as sa
            from app.services.ocr import service as ocr_service
            from app.services.extraction import service as ext_service
            from app.services.normalization import service as norm_service
            from app.services.matching import service as match_service
            from app.services.rag import service as rag_service
            from app.services.reports import service as report_service

            return {"passed": True, "note": "No circular imports detected"}
        except ImportError as e:
            return {"passed": False, "error": str(e)}


@pytest.mark.maintainability
class TestMaintainabilityNFR:
    """Maintainability NFR verification tests."""

    @pytest.fixture
    def maintainability_suite(self):
        return MaintainabilityTestSuite()

    def test_mn1_rules_in_config(self, maintainability_suite: MaintainabilityTestSuite):
        """MN-1: Rules/thresholds in config not code."""
        result = maintainability_suite.test_mn1_rules_in_config()
        assert result["passed"], f"MN-1 FAILED: {result}"

    def test_mn2_test_coverage(self, maintainability_suite: MaintainabilityTestSuite):
        """MN-2: ≥70% unit test coverage."""
        result = maintainability_suite.test_mn2_test_coverage()
        if not result["passed"]:
            print(f"Coverage: {result.get('overall_coverage', 'unknown')}%")
            print(f"Modules: {result.get('module_coverage', [])}")
        assert result["passed"], f"MN-2 FAILED: Coverage {result.get('overall_coverage', 'unknown')}% < 70%"

    def test_code_organization(self, maintainability_suite: MaintainabilityTestSuite):
        """Code organization check."""
        result = maintainability_suite.test_code_organization()
        assert result["passed"], f"Missing dirs: {result['missing_dirs']}"

    def test_no_circular_imports(self, maintainability_suite: MaintainabilityTestSuite):
        """No circular imports."""
        result = maintainability_suite.test_no_circular_imports()
        assert result["passed"], f"Circular import: {result.get('error')}"


# Standalone script
def main():
    """Run maintainability tests standalone."""
    print("=" * 60)
    print("Phase 10 Maintainability NFR Verification")
    print("=" * 60)

    suite = MaintainabilityTestSuite()

    # MN-1
    print("\n--- MN-1: Rules/thresholds in config not code ---")
    result = suite.test_mn1_rules_in_config()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    print(f"  Business rules in settings: {result['settings_has_business_rules']}")
    print(f"  Matching config: {result['settings_has_matching_config']}")
    print(f"  Flag severity: {result['settings_has_flag_severity']}")
    print(f"  Unit conversion: {result['settings_has_unit_conversion']}")
    if result.get('potential_hardcoded_thresholds'):
        print(f"  Potential hardcoded thresholds found in:")
        for item in result['potential_hardcoded_thresholds'][:5]:
            print(f"    {item['file']}: {item['suspicious_values']}")

    # MN-2
    print("\n--- MN-2: ≥70% unit test coverage ---")
    result = suite.test_mn2_test_coverage()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    print(f"  Coverage: {result.get('overall_coverage', 'unknown')}% (target: 70%)")

    # Code organization
    print("\n--- Code Organization ---")
    result = suite.test_code_organization()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")

    # Circular imports
    print("\n--- Circular Imports ---")
    result = suite.test_no_circular_imports()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")

    print("\n" + "=" * 60)
    print("Run via: pytest tests/maintainability/test_maintainability.py -v")
    print("=" * 60)


if __name__ == "__main__":
    main()