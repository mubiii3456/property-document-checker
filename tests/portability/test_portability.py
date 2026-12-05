"""
Portability Tests for Phase 10 NFR Verification

PT-1: Single Docker image + setup docs
"""
import pytest
import subprocess
import sys
from pathlib import Path
from typing import Any


class PortabilityTestSuite:
    """Portability test suite for NFR verification."""

    def __init__(self):
        self.violations: list[dict] = []

    def test_pt1_docker_setup(self) -> dict:
        """Test PT-1: Single Docker image + setup docs."""
        project_root = Path(__file__).parent.parent.parent

        # Check Docker files exist
        dockerfile = project_root / "Dockerfile"
        docker_compose = project_root / "docker-compose.yml"
        docker_compose_prod = project_root / "docker-compose.prod.yml"
        env_example = project_root / ".env.example"
        readme = project_root / "README.md"

        results = {
            "dockerfile_exists": dockerfile.exists(),
            "docker_compose_exists": docker_compose.exists(),
            "docker_compose_prod_exists": docker_compose_prod.exists(),
            "env_example_exists": env_example.exists(),
            "readme_exists": readme.exists(),
        }

        # Check Dockerfile content
        dockerfile_valid = False
        if dockerfile.exists():
            content = dockerfile.read_text()
            dockerfile_valid = all([
                "FROM python:" in content,
                "WORKDIR" in content,
                "COPY requirements" in content or "COPY pyproject.toml" in content,
                "RUN pip install" in content or "RUN uv pip install" in content,
                "COPY ." in content,
                "CMD" in content or "ENTRYPOINT" in content,
            ])

        # Check docker-compose.yml
        compose_valid = False
        if docker_compose.exists():
            content = docker_compose.read_text()
            compose_valid = all([
                "services:" in content,
                "api:" in content or "app:" in content,
                "db:" in content or "postgres:" in content,
                "volumes:" in content,
            ])

        # Check .env.example has required variables
        env_valid = False
        if env_example.exists():
            content = env_example.read_text()
            required_vars = [
                "DATABASE__URL",
                "SECURITY__SECRET_KEY",
                "OCR__VISION_LLM_API_KEY",
                "RAG__LLM_API_KEY",
                "STORAGE__UPLOAD_DIR",
            ]
            env_valid = all(var in content for var in required_vars)

        # Check README has setup instructions
        readme_valid = False
        if readme.exists():
            content = readme.read_text().lower()
            readme_valid = any(word in content for word in ["install", "setup", "run", "docker", "quickstart"])

        results.update({
            "dockerfile_valid": dockerfile_valid,
            "docker_compose_valid": compose_valid,
            "env_example_valid": env_valid,
            "readme_valid": readme_valid,
        })

        all_passed = all(results.values())

        return {
            "passed": all_passed,
            "checks": results,
            "note": "All Docker and setup files should be present and valid",
        }

    def test_single_docker_image(self) -> dict:
        """Test that a single Docker image can run the app."""
        project_root = Path(__file__).parent.parent.parent
        dockerfile = project_root / "Dockerfile"

        if not dockerfile.exists():
            return {"passed": False, "error": "Dockerfile not found"}

        content = dockerfile.read_text()

        # Check for multi-stage build (optional but good)
        has_multistage = content.count("FROM") >= 2

        # Check that it installs all dependencies
        has_system_deps = any(cmd in content for cmd in ["apt-get install", "apk add", "yum install"])
        has_python_deps = "pip install" in content or "uv pip install" in content or "poetry install" in content

        # Check for non-root user
        has_nonroot = "USER" in content and "root" not in content.split("USER")[1].split("\n")[0] if "USER" in content else False

        return {
            "passed": has_python_deps,
            "has_multistage": has_multistage,
            "has_system_deps": has_system_deps,
            "has_python_deps": has_python_deps,
            "has_nonroot_user": has_nonroot,
            "note": "Dockerfile should install all dependencies and run as non-root",
        }

    def test_docker_build(self) -> dict:
        """Test that Docker image builds successfully."""
        project_root = Path(__file__).parent.parent.parent

        try:
            result = subprocess.run(
                ["docker", "build", "-t", "pdc-test:latest", "."],
                capture_output=True,
                text=True,
                timeout=300,
                cwd=project_root,
            )

            return {
                "passed": result.returncode == 0,
                "build_output": result.stdout[-1000:] if result.returncode != 0 else "Build successful",
                "error": result.stderr[-1000:] if result.returncode != 0 else None,
            }
        except subprocess.TimeoutExpired:
            return {"passed": False, "error": "Docker build timed out (5 min)"}
        except FileNotFoundError:
            return {"passed": True, "skipped": "Docker not available in test environment"}

    def test_cross_platform_compatibility(self) -> dict:
        """Test that code doesn't have platform-specific assumptions."""
        project_root = Path(__file__).parent.parent.parent

        issues = []
        for py_file in project_root.rglob("*.py"):
            if "test_" in py_file.name or "__pycache__" in str(py_file):
                continue
            try:
                content = py_file.read_text()
                # Check for Windows-specific paths
                if "\\\\" in content and "C:\\" in content:
                    issues.append(f"{py_file}: Hardcoded Windows path")
                # Check for Unix-specific assumptions
                if "/tmp/" in content and "tempfile" not in content:
                    issues.append(f"{py_file}: Hardcoded /tmp path")
                # Check for shell commands
                if "subprocess.run" in content and "shell=True" in content:
                    issues.append(f"{py_file}: shell=True in subprocess")
            except Exception:
                pass

        return {
            "passed": len(issues) == 0,
            "issues": issues[:10],
            "note": "Code should be platform-agnostic",
        }


@pytest.mark.portability
class TestPortabilityNFR:
    """Portability NFR verification tests."""

    @pytest.fixture
    def portability_suite(self):
        return PortabilityTestSuite()

    def test_pt1_docker_setup(self, portability_suite: PortabilityTestSuite):
        """PT-1: Single Docker image + setup docs."""
        result = portability_suite.test_pt1_docker_setup()
        assert result["passed"], f"PT-1 FAILED: {result['checks']}"

    def test_single_docker_image(self, portability_suite: PortabilityTestSuite):
        """Single Docker image verification."""
        result = portability_suite.test_single_docker_image()
        assert result["passed"], f"Dockerfile issues: {result}"

    def test_docker_build(self, portability_suite: PortabilityTestSuite):
        """Docker build test."""
        result = portability_suite.test_docker_build()
        if not result["passed"] and "skipped" not in result:
            print(f"Docker build failed: {result.get('error')}")
        # Don't fail if Docker not available
        assert result["passed"] or "skipped" in result, f"Docker build failed: {result}"

    def test_cross_platform(self, portability_suite: PortabilityTestSuite):
        """Cross-platform compatibility."""
        result = portability_suite.test_cross_platform_compatibility()
        assert result["passed"], f"Platform issues: {result['issues']}"


def main():
    """Run portability tests standalone."""
    print("=" * 60)
    print("Phase 10 Portability NFR Verification")
    print("=" * 60)

    suite = PortabilityTestSuite()

    print("\n--- PT-1: Single Docker image + setup docs ---")
    result = suite.test_pt1_docker_setup()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    for check, passed in result["checks"].items():
        print(f"    {check}: {'✓' if passed else '✗'}")

    print("\n--- Docker Image Quality ---")
    result = suite.test_single_docker_image()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    print(f"  Multi-stage: {result['has_multistage']}")
    print(f"  System deps: {result['has_system_deps']}")
    print(f"  Python deps: {result['has_python_deps']}")
    print(f"  Non-root user: {result['has_nonroot_user']}")

    print("\n--- Docker Build ---")
    result = suite.test_docker_build()
    print(f"  Result: {'PASS' if result['passed'] else ('SKIP' if 'skipped' in result else 'FAIL')}")

    print("\n--- Cross-platform ---")
    result = suite.test_cross_platform_compatibility()
    print(f"  Result: {'PASS' if result['passed'] else 'FAIL'}")
    if result["issues"]:
        for issue in result["issues"]:
            print(f"    - {issue}")

    print("\n" + "=" * 60)
    print("Run via: pytest tests/portability/test_portability.py -v")
    print("=" * 60)


if __name__ == "__main__":
    main()