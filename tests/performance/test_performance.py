"""
Performance Tests for Phase 10 NFR Verification

PF-1: 3-doc case ≤90s (p95)
PF-2: Assistant answer ≤10s (median)
"""
import asyncio
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient

from app.config.settings import settings
from app.main import app


@dataclass
class PerformanceResult:
    """Performance measurement result."""
    operation: str
    duration_seconds: float
    success: bool
    error: str | None = None


class PerformanceTestSuite:
    """Performance test suite for NFR verification."""

    def __init__(self, base_url: str = "http://testserver"):
        self.base_url = base_url
        self.results: list[PerformanceResult] = []

    async def run_full_pipeline(self, client: AsyncClient, case_id: str, num_docs: int = 3) -> PerformanceResult:
        """Run full pipeline: create case -> upload docs -> extract -> match -> report."""
        start_time = time.perf_counter()
        try:
            # Create case
            resp = await client.post("/api/v1/cases", json={"case_id": case_id, "society": "DHA"})
            assert resp.status_code == 201, f"Case creation failed: {resp.text}"

            # Upload documents
            doc_ids = []
            for i in range(num_docs):
                # Create synthetic PDF content
                pdf_content = self._generate_synthetic_pdf(i)
                files = {"file": (f"doc_{i}.pdf", pdf_content, "application/pdf")}
                data = {"case_id": case_id}
                resp = await client.post("/api/v1/documents/upload", files=files, data=data)
                assert resp.status_code == 201, f"Upload failed: {resp.text}"
                doc_ids.append(resp.json()["doc_id"])

            # Wait for OCR processing (with timeout)
            await self._wait_for_processing(client, doc_ids, timeout=60)

            # Run extraction
            for doc_id in doc_ids:
                resp = await client.post(f"/api/v1/extraction/{doc_id}/extract", json={"force_reprocess": False})
                assert resp.status_code in (200, 202), f"Extraction failed: {resp.text}"

            # Wait for extraction
            await asyncio.sleep(2)

            # Run matching
            resp = await client.post(f"/api/v1/matching/{case_id}/run", json={"force_rerun": True})
            assert resp.status_code == 200, f"Matching failed: {resp.text}"

            # Wait for matching
            await asyncio.sleep(2)

            # Generate report
            resp = await client.post(f"/api/v1/reports/{case_id}/generate", json={"format": "json", "language": "en"})
            assert resp.status_code == 200, f"Report generation failed: {resp.text}"

            duration = time.perf_counter() - start_time
            return PerformanceResult(
                operation="full_pipeline_3docs",
                duration_seconds=duration,
                success=True,
            )
        except Exception as e:
            duration = time.perf_counter() - start_time
            return PerformanceResult(
                operation="full_pipeline_3docs",
                duration_seconds=duration,
                success=False,
                error=str(e),
            )

    async def run_rag_query(self, client: AsyncClient, question: str) -> PerformanceResult:
        """Run RAG knowledge assistant query."""
        start_time = time.perf_counter()
        try:
            resp = await client.post(
                "/api/v1/knowledge/ask",
                json={"question": question, "language": "en"}
            )
            assert resp.status_code == 200, f"RAG query failed: {resp.text}"
            duration = time.perf_counter() - start_time
            return PerformanceResult(
                operation="rag_query",
                duration_seconds=duration,
                success=True,
            )
        except Exception as e:
            duration = time.perf_counter() - start_time
            return PerformanceResult(
                operation="rag_query",
                duration_seconds=duration,
                success=False,
                error=str(e),
            )

    async def _wait_for_processing(self, client: AsyncClient, doc_ids: list[str], timeout: int = 60):
        """Wait for documents to finish processing."""
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            all_done = True
            for doc_id in doc_ids:
                resp = await client.get(f"/api/v1/documents/{doc_id}")
                if resp.status_code == 200:
                    status = resp.json()["status"]
                    if status not in ("done", "failed"):
                        all_done = False
                        break
            if all_done:
                return
            await asyncio.sleep(1)
        raise TimeoutError(f"Documents not processed within {timeout}s")

    def _generate_synthetic_pdf(self, index: int) -> bytes:
        """Generate synthetic PDF content for testing."""
        # Simple PDF with property document content
        content = f"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT /F1 12 Tf 100 700 Td (Property Document {index}) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000206 00000 n
trailer << /Size 5 /Root 1 0 R >>
startxref
298
%%EOF"""
        return content.encode()

    def calculate_percentile(self, values: list[float], percentile: float) -> float:
        """Calculate percentile of values."""
        if not values:
            return 0.0
        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]

    def verify_pf1(self, results: list[PerformanceResult]) -> dict[str, Any]:
        """Verify PF-1: 3-doc case ≤90s (p95)."""
        durations = [r.duration_seconds for r in results if r.success and r.operation == "full_pipeline_3docs"]
        if not durations:
            return {"passed": False, "reason": "No successful runs"}

        p95 = self.calculate_percentile(durations, 95)
        median = statistics.median(durations)
        avg = statistics.mean(durations)

        return {
            "passed": p95 <= 90.0,
            "p95_seconds": round(p95, 2),
            "median_seconds": round(median, 2),
            "avg_seconds": round(avg, 2),
            "target_p95_seconds": 90.0,
            "sample_size": len(durations),
        }

    def verify_pf2(self, results: list[PerformanceResult]) -> dict[str, Any]:
        """Verify PF-2: Assistant answer ≤10s (median)."""
        durations = [r.duration_seconds for r in results if r.success and r.operation == "rag_query"]
        if not durations:
            return {"passed": False, "reason": "No successful runs"}

        median = statistics.median(durations)
        p95 = self.calculate_percentile(durations, 95)
        avg = statistics.mean(durations)

        return {
            "passed": median <= 10.0,
            "median_seconds": round(median, 2),
            "p95_seconds": round(p95, 2),
            "avg_seconds": round(avg, 2),
            "target_median_seconds": 10.0,
            "sample_size": len(durations),
        }


@pytest.mark.performance
class TestPerformanceNFR:
    """Performance NFR verification tests."""

    @pytest.fixture
    def perf_suite(self):
        return PerformanceTestSuite()

    @pytest.fixture
    async def async_client(self):
        async with AsyncClient(app=app, base_url="http://testserver") as client:
            yield client

    async def test_pf1_three_doc_case_p95(self, perf_suite: PerformanceTestSuite, async_client: AsyncClient):
        """
        PF-1: 3-doc case ≤90s (p95)
        Run multiple iterations to get statistical significance.
        """
        num_runs = 10  # Minimum for p95 calculation
        results = []

        for i in range(num_runs):
            case_id = f"PERF-PF1-{i:03d}"
            result = await perf_suite.run_full_pipeline(async_client, case_id, num_docs=3)
            results.append(result)
            perf_suite.results.append(result)
            print(f"Run {i+1}/{num_runs}: {result.duration_seconds:.2f}s {'✓' if result.success else '✗'}")

        verification = perf_suite.verify_pf1(results)
        print(f"\nPF-1 Verification: {verification}")

        # Assert for test framework
        assert verification["passed"], f"PF-1 FAILED: p95={verification['p95_seconds']}s > 90s target"

    async def test_pf2_rag_query_median(self, perf_suite: PerformanceTestSuite, async_client: AsyncClient):
        """
        PF-2: Assistant answer ≤10s (median)
        Test with various question types.
        """
        questions = [
            "What is the process for property mutation in DHA?",
            "How to verify ownership documents?",
            "What are common encumbrances on property?",
            "Explain the difference between fard and registry",
            "What documents are needed for property transfer?",
        ]

        num_runs_per_question = 5
        results = []

        for question in questions:
            for i in range(num_runs_per_question):
                result = await perf_suite.run_rag_query(async_client, question)
                results.append(result)
                perf_suite.results.append(result)
                print(f"RAG Query: {result.duration_seconds:.2f}s {'✓' if result.success else '✗'}")

        verification = perf_suite.verify_pf2(results)
        print(f"\nPF-2 Verification: {verification}")

        assert verification["passed"], f"PF-2 FAILED: median={verification['median_seconds']}s > 10s target"


# Standalone script entry point for manual runs
async def main():
    """Run performance tests standalone."""
    print("=" * 60)
    print("Phase 10 Performance NFR Verification")
    print("=" * 60)

    perf_suite = PerformanceTestSuite()

    async with AsyncClient(app=app, base_url="http://testserver") as client:
        # PF-1 Test
        print("\n--- PF-1: 3-doc case ≤90s (p95) ---")
        pf1_results = []
        for i in range(10):
            case_id = f"PERF-PF1-{i:03d}"
            result = await perf_suite.run_full_pipeline(client, case_id, num_docs=3)
            pf1_results.append(result)
            perf_suite.results.append(result)
            print(f"  Run {i+1}: {result.duration_seconds:.2f}s {'✓' if result.success else '✗'}")

        pf1_verification = perf_suite.verify_pf1(pf1_results)
        print(f"\nPF-1 Result: {'PASS' if pf1_verification['passed'] else 'FAIL'}")
        print(f"  p95: {pf1_verification['p95_seconds']}s (target: ≤90s)")
        print(f"  median: {pf1_verification['median_seconds']}s")
        print(f"  avg: {pf1_verification['avg_seconds']}s")

        # PF-2 Test
        print("\n--- PF-2: Assistant answer ≤10s (median) ---")
        questions = [
            "What is the process for property mutation in DHA?",
            "How to verify ownership documents?",
            "What are common encumbrances on property?",
        ]
        pf2_results = []
        for question in questions:
            for i in range(5):
                result = await perf_suite.run_rag_query(client, question)
                pf2_results.append(result)
                perf_suite.results.append(result)
                print(f"  Query: {result.duration_seconds:.2f}s {'✓' if result.success else '✗'}")

        pf2_verification = perf_suite.verify_pf2(pf2_results)
        print(f"\nPF-2 Result: {'PASS' if pf2_verification['passed'] else 'FAIL'}")
        print(f"  median: {pf2_verification['median_seconds']}s (target: ≤10s)")
        print(f"  p95: {pf2_verification['p95_seconds']}s")
        print(f"  avg: {pf2_verification['avg_seconds']}s")

        # Summary
        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        print(f"PF-1 (3-doc pipeline p95): {'PASS' if pf1_verification['passed'] else 'FAIL'}")
        print(f"PF-2 (RAG median): {'PASS' if pf2_verification['passed'] else 'FAIL'}")
        print(f"Overall: {'ALL PASS' if pf1_verification['passed'] and pf2_verification['passed'] else 'SOME FAILED'}")


if __name__ == "__main__":
    asyncio.run(main())