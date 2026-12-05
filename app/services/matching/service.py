"""Matching service - orchestrates cross-document matching and red flag generation."""
import uuid
from dataclasses import dataclass
from typing import Any
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.logging import logger
from app.models.case import Case
from app.models.document import Document
from app.models.extracted_record import ExtractedRecord
from app.models.flag import Flag, FlagSeverity, FlagStatus
from app.models.rule_result import RuleResult, RuleResultStatus
from app.services.normalization.service import normalization_service, NormalizedRecord
from app.services.matching.rules import (
    MatchingRules,
    RuleID,
    RuleEvaluationContext,
    RuleResult as RuleEvalResult,
    get_all_rule_definitions,
)


@dataclass
class MatchingResult:
    """Result of matching process for a case."""
    case_id: str
    rule_results: dict[RuleID, RuleEvalResult]
    flags_created: list[str]  # flag_ids
    total_rules: int
    passed: int
    failed: int
    not_checked: int
    errors: int


class MatchingService:
    """
    Cross-document matching service.

    FR-MT-1: Owner/seller name matching (exact + fuzzy)
    FR-MT-2: Father's name comparison
    FR-MT-3: Plot/Khasra comparison
    FR-MT-4: Area comparison (post unit conversion, tolerance default 5%)
    FR-MT-5: Encumbrance detection
    FR-MT-6: Date order validation
    FR-MT-7: Society document checklist
    FR-MT-8: Flag structure (ID, severity, title, description, evidence, confidence, next step)
    FR-MT-9: Missing input handling (Rule = "not checked" when inputs missing)
    FR-MT-10: Rule result listing (Pass/fail/not-checked for all rules)
    """

    def __init__(self):
        self.matching_rules = MatchingRules(settings)
        self.normalization = normalization_service

    async def run_matching(self, case_id: str, db: AsyncSession) -> MatchingResult:
        """
        Run cross-document matching for a case.

        Args:
            case_id: Case ID
            db: Database session

        Returns:
            MatchingResult with all rule results and flags
        """
        logger.info(f"Starting cross-document matching for case {case_id}")

        # Get case
        case_result = await db.execute(select(Case).where(Case.case_id == case_id))
        case = case_result.scalar_one_or_none()

        if not case:
            raise ValueError(f"Case not found: {case_id}")

        # Get all documents with extracted and normalized data
        doc_result = await db.execute(
            select(Document).where(Document.case_id == case_id)
        )
        documents = doc_result.scalars().all()

        if not documents:
            raise ValueError(f"No documents found for case {case_id}")

        # Build document data for matching
        doc_data = []
        for doc in documents:
            # Get extracted record
            rec_result = await db.execute(
                select(ExtractedRecord).where(ExtractedRecord.doc_id == doc.doc_id)
            )
            extracted = rec_result.scalar_one_or_none()

            if extracted:
                # Normalize the extracted fields
                normalized = self.normalization.normalize_record(
                    doc_id=doc.doc_id,
                    doc_type=doc.doc_type.value,
                    fields={k: v.get("value") for k, v in extracted.fields.items()},
                    confidences=extracted.confidences,
                )

                doc_data.append({
                    "doc_id": doc.doc_id,
                    "doc_type": doc.doc_type.value,
                    "fields": {k: v.get("value") for k, v in extracted.fields.items()},
                    "confidences": extracted.confidences,
                    "normalized_fields": normalized.normalized_fields,
                    "normalized_confidences": normalized.confidence_scores,
                })
            else:
                logger.warning(f"No extracted record for document {doc.doc_id}")

        if not doc_data:
            raise ValueError("No extracted data available for matching")

        # Create evaluation context
        context = RuleEvaluationContext(
            case_id=case_id,
            society=case.society,
            documents=doc_data,
            settings=settings,
        )

        # Evaluate all rules
        rule_results = self.matching_rules.evaluate_all(context)

        # Store rule results in database
        await self._store_rule_results(case_id, rule_results, db)

        # Generate flags from failed rules
        flags_created = await self._generate_flags(case_id, rule_results, db)

        # Count results
        passed = sum(1 for r in rule_results.values() if r.is_pass)
        failed = sum(1 for r in rule_results.values() if r.is_fail)
        not_checked = sum(1 for r in rule_results.values() if r.is_not_checked)
        errors = sum(1 for r in rule_results.values() if r.status == "error")

        result = MatchingResult(
            case_id=case_id,
            rule_results=rule_results,
            flags_created=flags_created,
            total_rules=len(rule_results),
            passed=passed,
            failed=failed,
            not_checked=not_checked,
            errors=errors,
        )

        logger.info(
            f"Matching complete for case {case_id}: "
            f"{passed} passed, {failed} failed, {not_checked} not checked, {len(flags_created)} flags"
        )

        await db.commit()
        return result

    async def _store_rule_results(
        self,
        case_id: str,
        rule_results: dict[RuleID, RuleEvalResult],
        db: AsyncSession,
    ) -> None:
        """Store rule results in database."""
        for rule_id, result in rule_results.items():
            # Map status
            status_map = {
                "pass": RuleResultStatus.PASS,
                "fail": RuleResultStatus.FAIL,
                "not_checked": RuleResultStatus.NOT_CHECKED,
                "error": RuleResultStatus.ERROR,
            }

            rule_result = RuleResult(
                case_id=case_id,
                rule_id=rule_id.value,
                result=status_map.get(result.status, RuleResultStatus.ERROR),
                details=result.details,
                fields_compared=str(result.fields_compared) if result.fields_compared else None,
            )

            # Upsert (delete existing first due to unique constraint)
            existing_result = await db.execute(
                select(RuleResult).where(
                    RuleResult.case_id == case_id,
                    RuleResult.rule_id == rule_id.value
                )
            )
            existing = existing_result.scalar_one_or_none()
            if existing:
                await db.delete(existing)

            db.add(rule_result)

        await db.flush()

    async def _generate_flags(
        self,
        case_id: str,
        rule_results: dict[RuleID, RuleEvalResult],
        db: AsyncSession,
    ) -> list[str]:
        """Generate flags from failed rule results."""
        from app.models.flag import FlagSeverity

        flag_ids = []

        for rule_id, result in rule_results.items():
            if not result.is_fail:
                continue

            # Get rule definition for severity
            rule_defs = get_all_rule_definitions()
            rule_def = next((d for d in rule_defs if d.rule_id == rule_id), None)
            severity_str = rule_def.severity if rule_def else "medium"

            # Map severity string to enum
            severity_map = {
                "high": FlagSeverity.HIGH,
                "medium": FlagSeverity.MEDIUM,
                "low": FlagSeverity.LOW,
            }
            severity = severity_map.get(severity_str, FlagSeverity.MEDIUM)

            # Create flag
            flag_id = f"FLG-{uuid.uuid4().hex[:8].upper()}"
            flag = Flag(
                flag_id=flag_id,
                case_id=case_id,
                rule_id=rule_id.value,
                severity=severity,
                title=rule_def.name if rule_def else f"Rule {rule_id.value} Failed",
                description=result.details or f"Rule {rule_id.value} evaluation failed",
                evidence=result.evidence,
                confidence=result.confidence,
                suggested_next_step=result.suggested_next_step,
                status=FlagStatus.OPEN,
            )

            db.add(flag)
            flag_ids.append(flag_id)

        await db.flush()
        return flag_ids

    async def get_flags(self, case_id: str, db: AsyncSession) -> list[Flag]:
        """Get all flags for a case."""
        result = await db.execute(
            select(Flag)
            .where(Flag.case_id == case_id)
            .order_by(Flag.severity.desc(), Flag.created_at.desc())
        )
        return result.scalars().all()

    async def get_rule_results(self, case_id: str, db: AsyncSession) -> list[RuleResult]:
        """Get all rule results for a case."""
        result = await db.execute(
            select(RuleResult)
            .where(RuleResult.case_id == case_id)
            .order_by(RuleResult.rule_id)
        )
        return result.scalars().all()

    async def get_matching_summary(self, case_id: str, db: AsyncSession) -> dict[str, Any]:
        """Get matching summary for a case."""
        flags = await self.get_flags(case_id, db)
        rule_results = await self.get_rule_results(case_id, db)

        severity_counts = {"high": 0, "medium": 0, "low": 0}
        for flag in flags:
            severity_counts[flag.severity.value] += 1

        result_counts = {"pass": 0, "fail": 0, "not_checked": 0, "error": 0}
        for rr in rule_results:
            result_counts[rr.result.value] += 1

        return {
            "case_id": case_id,
            "total_flags": len(flags),
            "flags_by_severity": severity_counts,
            "total_rules": len(rule_results),
            "rules_by_result": result_counts,
            "flags": [
                {
                    "flag_id": f.flag_id,
                    "rule_id": f.rule_id,
                    "severity": f.severity.value,
                    "title": f.title,
                    "description": f.description,
                    "confidence": f.confidence,
                    "status": f.status.value,
                    "suggested_next_step": f.suggested_next_step,
                }
                for f in flags
            ],
            "rule_results": [
                {
                    "rule_id": r.rule_id,
                    "result": r.result.value,
                    "details": r.details,
                    "fields_compared": r.fields_compared,
                }
                for r in rule_results
            ],
        }


# Global instance
matching_service = MatchingService()