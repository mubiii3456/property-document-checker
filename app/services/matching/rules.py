"""Business rules for cross-document matching (BR-01 to BR-11)."""
import enum
from dataclasses import dataclass, field
from datetime import date
from typing import Any


class RuleID(str, enum.Enum):
    """Business rule identifiers matching settings.business_rules."""
    BR_01 = "BR-01"  # Owner name mismatch (Sale Deed vs Fard)
    BR_02 = "BR-02"  # Owner name fuzzy match (Sale Deed vs Mutation/NOC)
    BR_03 = "BR-03"  # Area discrepancy (Fard vs Sale Deed)
    BR_04 = "BR-04"  # Encumbrance conflict (Fard encumbrance vs Sale Deed)
    BR_05 = "BR-05"  # Area discrepancy (Mutation vs Sale Deed) - medium
    BR_06 = "BR-06"  # Encumbrance acknowledgment missing (Sale Deed)
    BR_07 = "BR-07"  # Date order violation (Mutation/NOC before Sale Deed)
    BR_08 = "BR-08"  # Document type conflict (duplicate types)
    BR_09 = "BR-09"  # Required document missing
    BR_10 = "BR-10"  # Plot/Khasra mismatch
    BR_11 = "BR-11"  # Low confidence extraction


class RuleCategory(str, enum.Enum):
    """Rule categories for grouping."""
    OWNER_NAME = "owner_name"
    AREA = "area"
    ENCUMBRANCE = "encumbrance"
    DATE_ORDER = "date_order"
    DOCUMENT_TYPE = "document_type"
    PLOT_KHASRA = "plot_khasra"
    CONFIDENCE = "confidence"


@dataclass
class RuleDefinition:
    """Definition of a business rule."""
    rule_id: RuleID
    name: str
    description: str
    category: RuleCategory
    severity: str  # high, medium, low
    enabled: bool = True
    required_doc_types: list[str] = field(default_factory=list)  # Document types needed
    config_keys: list[str] = field(default_factory=list)  # Config keys from settings


# Rule definitions matching the 11 business rules from settings
RULE_DEFINITIONS: dict[RuleID, RuleDefinition] = {
    RuleID.BR_01: RuleDefinition(
        rule_id=RuleID.BR_01,
        name="Owner Name Mismatch (Sale Deed vs Fard)",
        description="Owner/seller name in Sale Deed must exactly match Fard record",
        category=RuleCategory.OWNER_NAME,
        severity="high",
        required_doc_types=["sale_deed", "fard"],
        config_keys=["business_rules.BR-01.enabled", "business_rules.BR-01.severity"],
    ),
    RuleID.BR_02: RuleDefinition(
        rule_id=RuleID.BR_02,
        name="Owner Name Fuzzy Match (Sale Deed vs Mutation/NOC)",
        description="Owner/seller name in Sale Deed should fuzzy-match Mutation/NOC (threshold configurable)",
        category=RuleCategory.OWNER_NAME,
        severity="high",
        required_doc_types=["sale_deed", "mutation", "noc"],
        config_keys=["business_rules.BR-02.enabled", "business_rules.BR-02.severity", "business_rules.BR-02.fuzzy_threshold"],
    ),
    RuleID.BR_03: RuleDefinition(
        rule_id=RuleID.BR_03,
        name="Area Discrepancy (Fard vs Sale Deed)",
        description="Area in Fard must match Sale Deed within tolerance (default 5%)",
        category=RuleCategory.AREA,
        severity="high",
        required_doc_types=["fard", "sale_deed"],
        config_keys=["business_rules.BR-03.enabled", "business_rules.BR-03.severity"],
    ),
    RuleID.BR_04: RuleDefinition(
        rule_id=RuleID.BR_04,
        name="Encumbrance Conflict (Fard vs Sale Deed)",
        description="Fard shows encumbrance but Sale Deed doesn't acknowledge it",
        category=RuleCategory.ENCUMBRANCE,
        severity="high",
        required_doc_types=["fard", "sale_deed"],
        config_keys=["business_rules.BR-04.enabled", "business_rules.BR-04.severity", "matching.encumbrance_check_enabled"],
    ),
    RuleID.BR_05: RuleDefinition(
        rule_id=RuleID.BR_05,
        name="Area Discrepancy (Mutation vs Sale Deed)",
        description="Area in Mutation must match Sale Deed within tolerance (default 5%)",
        category=RuleCategory.AREA,
        severity="medium",
        required_doc_types=["mutation", "sale_deed"],
        config_keys=["business_rules.BR-05.enabled", "business_rules.BR-05.severity", "business_rules.BR-05.tolerance"],
    ),
    RuleID.BR_06: RuleDefinition(
        rule_id=RuleID.BR_06,
        name="Encumbrance Acknowledgment Missing",
        description="Sale Deed must acknowledge any encumbrance found in Fard",
        category=RuleCategory.ENCUMBRANCE,
        severity="medium",
        required_doc_types=["fard", "sale_deed"],
        config_keys=["business_rules.BR-06.enabled", "business_rules.BR-06.severity"],
    ),
    RuleID.BR_07: RuleDefinition(
        rule_id=RuleID.BR_07,
        name="Date Order Violation",
        description="Mutation/NOC dates must be before Sale Deed registration date",
        category=RuleCategory.DATE_ORDER,
        severity="medium",
        required_doc_types=["mutation", "noc", "sale_deed"],
        config_keys=["business_rules.BR-07.enabled", "business_rules.BR-07.severity", "business_rules.BR-07.months", "matching.date_order_check_enabled"],
    ),
    RuleID.BR_08: RuleDefinition(
        rule_id=RuleID.BR_08,
        name="Duplicate Document Type",
        description="Multiple documents of the same type may indicate conflict",
        category=RuleCategory.DOCUMENT_TYPE,
        severity="medium",
        required_doc_types=["sale_deed", "fard", "mutation", "noc"],
        config_keys=["business_rules.BR-08.enabled", "business_rules.BR-08.severity"],
    ),
    RuleID.BR_09: RuleDefinition(
        rule_id=RuleID.BR_09,
        name="Required Document Missing",
        description="Check if all required documents per society are present",
        category=RuleCategory.DOCUMENT_TYPE,
        severity="medium",
        required_doc_types=["sale_deed", "fard", "mutation", "noc"],
        config_keys=["business_rules.BR-09.enabled", "business_rules.BR-09.severity"],
    ),
    RuleID.BR_10: RuleDefinition(
        rule_id=RuleID.BR_10,
        name="Plot/Khasra Mismatch",
        description="Plot and Khasra numbers must match across all documents",
        category=RuleCategory.PLOT_KHASRA,
        severity="low",
        required_doc_types=["sale_deed", "fard", "mutation", "noc"],
        config_keys=["business_rules.BR-10.enabled", "business_rules.BR-10.severity", "business_rules.BR-10.fuzzy_threshold"],
    ),
    RuleID.BR_11: RuleDefinition(
        rule_id=RuleID.BR_11,
        name="Low Confidence Extraction",
        description="Flag fields extracted with confidence below threshold",
        category=RuleCategory.CONFIDENCE,
        severity="low",
        required_doc_types=["sale_deed", "fard", "mutation", "noc"],
        config_keys=["business_rules.BR-11.enabled", "business_rules.BR-11.severity", "business_rules.BR-11.confidence_threshold"],
    ),
}


@dataclass
class RuleEvaluationContext:
    """Context for evaluating a rule against a case's documents."""
    case_id: str
    society: str | None
    documents: list[dict]  # List of {doc_id, doc_type, normalized_fields, confidences}
    settings: Any  # Settings object for thresholds


@dataclass
class RuleResult:
    """Result of evaluating a single rule."""
    rule_id: RuleID
    status: str  # pass, fail, not_checked, error
    details: str | None = None
    fields_compared: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    suggested_next_step: str | None = None

    @property
    def is_fail(self) -> bool:
        return self.status == "fail"

    @property
    def is_pass(self) -> bool:
        return self.status == "pass"

    @property
    def is_not_checked(self) -> bool:
        return self.status == "not_checked"


class MatchingRules:
    """
    Evaluates all business rules for cross-document matching.

    Implements BR-01 through BR-11 from the SRS.
    """

    def __init__(self, settings):
        self.settings = settings
        self.rule_defs = RULE_DEFINITIONS

    def _get_rule_config(self, rule_id: RuleID, key: str, default=None):
        """Get configuration value for a rule."""
        try:
            return getattr(self.settings.business_rules.get(rule_id.value, {}), key, default)
        except (AttributeError, KeyError):
            return default

    def _is_rule_enabled(self, rule_id: RuleID) -> bool:
        """Check if a rule is enabled in settings."""
        rule_config = self.settings.business_rules.get(rule_id.value, {})
        return rule_config.get("enabled", True)

    def _get_severity(self, rule_id: RuleID) -> str:
        """Get severity for a rule."""
        rule_config = self.settings.business_rules.get(rule_id.value, {})
        return rule_config.get("severity", "medium")

    def evaluate_all(self, context: RuleEvaluationContext) -> dict[RuleID, RuleResult]:
        """
        Evaluate all enabled rules against the case documents.

        Args:
            context: Case documents and settings

        Returns:
            Dict of rule_id -> RuleResult
        """
        results = {}

        # Group documents by type for easier access
        docs_by_type = {}
        for doc in context.documents:
            doc_type = doc.get("doc_type", "unknown")
            if doc_type not in docs_by_type:
                docs_by_type[doc_type] = []
            docs_by_type[doc_type].append(doc)

        # Evaluate each rule
        if self._is_rule_enabled(RuleID.BR_01):
            results[RuleID.BR_01] = self._eval_br_01(context, docs_by_type)
        else:
            results[RuleID.BR_01] = RuleResult(rule_id=RuleID.BR_01, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_02):
            results[RuleID.BR_02] = self._eval_br_02(context, docs_by_type)
        else:
            results[RuleID.BR_02] = RuleResult(rule_id=RuleID.BR_02, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_03):
            results[RuleID.BR_03] = self._eval_br_03(context, docs_by_type)
        else:
            results[RuleID.BR_03] = RuleResult(rule_id=RuleID.BR_03, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_04):
            results[RuleID.BR_04] = self._eval_br_04(context, docs_by_type)
        else:
            results[RuleID.BR_04] = RuleResult(rule_id=RuleID.BR_04, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_05):
            results[RuleID.BR_05] = self._eval_br_05(context, docs_by_type)
        else:
            results[RuleID.BR_05] = RuleResult(rule_id=RuleID.BR_05, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_06):
            results[RuleID.BR_06] = self._eval_br_06(context, docs_by_type)
        else:
            results[RuleID.BR_06] = RuleResult(rule_id=RuleID.BR_06, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_07):
            results[RuleID.BR_07] = self._eval_br_07(context, docs_by_type)
        else:
            results[RuleID.BR_07] = RuleResult(rule_id=RuleID.BR_07, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_08):
            results[RuleID.BR_08] = self._eval_br_08(context, docs_by_type)
        else:
            results[RuleID.BR_08] = RuleResult(rule_id=RuleID.BR_08, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_09):
            results[RuleID.BR_09] = self._eval_br_09(context, docs_by_type)
        else:
            results[RuleID.BR_09] = RuleResult(rule_id=RuleID.BR_09, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_10):
            results[RuleID.BR_10] = self._eval_br_10(context, docs_by_type)
        else:
            results[RuleID.BR_10] = RuleResult(rule_id=RuleID.BR_10, status="not_checked", details="Rule disabled")

        if self._is_rule_enabled(RuleID.BR_11):
            results[RuleID.BR_11] = self._eval_br_11(context, docs_by_type)
        else:
            results[RuleID.BR_11] = RuleResult(rule_id=RuleID.BR_11, status="not_checked", details="Rule disabled")

        return results

    def _get_field(self, doc: dict, field_name: str, use_normalized: bool = True) -> Any:
        """Get field value from document (normalized or raw)."""
        fields = doc.get("normalized_fields") if use_normalized else doc.get("fields")
        if fields and field_name in fields:
            return fields[field_name]
        # Also check confidences dict for values
        return None

    def _get_all_field_values(self, docs_by_type: dict, doc_types: list[str], field_name: str, use_normalized: bool = True) -> list[tuple[str, Any]]:
        """Get all values for a field across specified document types."""
        values = []
        for dt in doc_types:
            if dt in docs_by_type:
                for doc in docs_by_type[dt]:
                    val = self._get_field(doc, field_name, use_normalized)
                    if val is not None:
                        values.append((doc["doc_id"], val))
        return values

    # BR-01: Owner name exact match (Sale Deed vs Fard)
    def _eval_br_01(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Owner/seller name in Sale Deed must exactly match Fard record."""
        sale_deeds = docs_by_type.get("sale_deed", [])
        fards = docs_by_type.get("fard", [])

        if not sale_deeds or not fards:
            return RuleResult(
                rule_id=RuleID.BR_01,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Fard"
            )

        # Compare seller_name from sale_deed with owner_name from fard
        # Also check buyer_name vs new_owner if present
        evidence = {}
        all_match = True
        fields_compared = []

        for sd in sale_deeds:
            for fard in fards:
                # Check seller/owner name
                sd_seller = self._get_field(sd, "seller_name")
                fard_owner = self._get_field(fard, "owner_name")

                if sd_seller and fard_owner:
                    fields_compared.extend(["seller_name", "owner_name"])
                    match = sd_seller.strip().lower() == fard_owner.strip().lower()
                    evidence[f"seller_vs_owner_{sd['doc_id']}_{fard['doc_id']}"] = {
                        "sale_deed_seller": sd_seller,
                        "fard_owner": fard_owner,
                        "match": match,
                    }
                    if not match:
                        all_match = False

                # Check buyer/new owner
                sd_buyer = self._get_field(sd, "buyer_name")
                fard_new = self._get_field(fard, "new_owner")
                if sd_buyer and fard_new:
                    fields_compared.extend(["buyer_name", "new_owner"])
                    match = sd_buyer.strip().lower() == fard_new.strip().lower()
                    evidence[f"buyer_vs_new_{sd['doc_id']}_{fard['doc_id']}"] = {
                        "sale_deed_buyer": sd_buyer,
                        "fard_new_owner": fard_new,
                        "match": match,
                    }
                    if not match:
                        all_match = False

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_01,
                status="not_checked",
                details="Required fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_01,
            status="pass" if all_match else "fail",
            details="Owner names match exactly" if all_match else "Owner name mismatch between Sale Deed and Fard",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=1.0 if all_match else 0.9,
            suggested_next_step="Verify owner names in both documents" if not all_match else None
        )

    # BR-02: Owner name fuzzy match (Sale Deed vs Mutation/NOC)
    def _eval_br_02(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Owner/seller name fuzzy match between Sale Deed and Mutation/NOC."""
        from app.services.normalization.service import normalization_service

        sale_deeds = docs_by_type.get("sale_deed", [])
        mutations = docs_by_type.get("mutation", [])
        nocs = docs_by_type.get("noc", [])

        if not sale_deeds or (not mutations and not nocs):
            return RuleResult(
                rule_id=RuleID.BR_02,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Mutation/NOC"
            )

        threshold = self.settings.business_rules.get("BR-02", {}).get("fuzzy_threshold", 0.85)
        evidence = {}
        all_match = True
        fields_compared = []

        for sd in sale_deeds:
            sd_seller = self._get_field(sd, "seller_name")
            sd_buyer = self._get_field(sd, "buyer_name")

            # Compare with mutations
            for mut in mutations:
                mut_owner = self._get_field(mut, "owner_name")
                mut_prev = self._get_field(mut, "previous_owner")
                mut_new = self._get_field(mut, "new_owner")

                if sd_seller and (mut_owner or mut_prev):
                    fields_compared.extend(["seller_name", "owner_name", "previous_owner"])
                    match, sim = normalization_service.compare_names(sd_seller, mut_owner or mut_prev, threshold)
                    evidence[f"seller_vs_mut_{sd['doc_id']}_{mut['doc_id']}"] = {
                        "sale_deed_seller": sd_seller,
                        "mutation_owner": mut_owner or mut_prev,
                        "similarity": sim,
                        "match": match,
                    }
                    if not match:
                        all_match = False

                if sd_buyer and mut_new:
                    fields_compared.extend(["buyer_name", "new_owner"])
                    match, sim = normalization_service.compare_names(sd_buyer, mut_new, threshold)
                    evidence[f"buyer_vs_new_mut_{sd['doc_id']}_{mut['doc_id']}"] = {
                        "sale_deed_buyer": sd_buyer,
                        "mutation_new_owner": mut_new,
                        "similarity": sim,
                        "match": match,
                    }
                    if not match:
                        all_match = False

            # Compare with NOCs
            for noc in nocs:
                noc_owner = self._get_field(noc, "owner_name")
                if sd_seller and noc_owner:
                    fields_compared.extend(["seller_name", "owner_name"])
                    match, sim = normalization_service.compare_names(sd_seller, noc_owner, threshold)
                    evidence[f"seller_vs_noc_{sd['doc_id']}_{noc['doc_id']}"] = {
                        "sale_deed_seller": sd_seller,
                        "noc_owner": noc_owner,
                        "similarity": sim,
                        "match": match,
                    }
                    if not match:
                        all_match = False

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_02,
                status="not_checked",
                details="Required name fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_02,
            status="pass" if all_match else "fail",
            details=f"Owner names fuzzy match (threshold={threshold})" if all_match else f"Owner name fuzzy mismatch (threshold={threshold})",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.85 if all_match else 0.8,
            suggested_next_step="Verify name spellings across documents" if not all_match else None
        )

    # BR-03: Area discrepancy (Fard vs Sale Deed) - High severity
    def _eval_br_03(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Area in Fard must match Sale Deed within tolerance."""
        from app.services.normalization.service import normalization_service

        sale_deeds = docs_by_type.get("sale_deed", [])
        fards = docs_by_type.get("fard", [])

        if not sale_deeds or not fards:
            return RuleResult(
                rule_id=RuleID.BR_03,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Fard"
            )

        evidence = {}
        all_match = True
        fields_compared = []

        for sd in sale_deeds:
            sd_area_val = self._get_field(sd, "area_value")
            sd_area_unit = self._get_field(sd, "area_unit")

            for fard in fards:
                fard_area_val = self._get_field(fard, "area_value")
                fard_area_unit = self._get_field(fard, "area_unit")

                if sd_area_val and sd_area_unit and fard_area_val and fard_area_unit:
                    fields_compared.extend(["area_value", "area_unit"])
                    try:
                        match, diff_pct = normalization_service.compare_areas(
                            float(sd_area_val), sd_area_unit,
                            float(fard_area_val), fard_area_unit
                        )
                        evidence[f"area_{sd['doc_id']}_{fard['doc_id']}"] = {
                            "sale_deed_area": f"{sd_area_val} {sd_area_unit}",
                            "fard_area": f"{fard_area_val} {fard_area_unit}",
                            "difference_percent": diff_pct,
                            "match": match,
                        }
                        if not match:
                            all_match = False
                    except (ValueError, TypeError) as e:
                        evidence[f"area_{sd['doc_id']}_{fard['doc_id']}"] = {
                            "error": f"Invalid area values: {e}",
                            "match": False,
                        }
                        all_match = False

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_03,
                status="not_checked",
                details="Required area fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_03,
            status="pass" if all_match else "fail",
            details="Area matches within tolerance" if all_match else "Area discrepancy between Sale Deed and Fard",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.9 if all_match else 0.85,
            suggested_next_step="Verify area measurements in both documents" if not all_match else None
        )

    # BR-04: Encumbrance conflict (Fard encumbrance vs Sale Deed acknowledgment)
    def _eval_br_04(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Fard shows encumbrance but Sale Deed doesn't acknowledge it."""
        if not self.settings.matching.encumbrance_check_enabled:
            return RuleResult(
                rule_id=RuleID.BR_04,
                status="not_checked",
                details="Encumbrance check disabled in settings"
            )

        sale_deeds = docs_by_type.get("sale_deed", [])
        fards = docs_by_type.get("fard", [])

        if not sale_deeds or not fards:
            return RuleResult(
                rule_id=RuleID.BR_04,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Fard"
            )

        evidence = {}
        has_issue = False
        fields_compared = []

        for sd in sale_deeds:
            for fard in fards:
                # Check Fard for encumbrance
                fard_encumbrance = self._get_field(fard, "encumbrance")
                fard_encumbrance_details = self._get_field(fard, "encumbrance_details")

                # Check Sale Deed for encumbrance acknowledgment
                sd_encumbrance_ack = self._get_field(sd, "encumbrance_acknowledged")
                sd_encumbrance_details = self._get_field(sd, "encumbrance_details")

                if fard_encumbrance:
                    fields_compared.extend(["encumbrance", "encumbrance_acknowledged", "encumbrance_details"])
                    fard_has_encumbrance = str(fard_encumbrance).strip().lower() in ("yes", "true", "1", "ev", "بھی")
                    sd_acknowledges = str(sd_encumbrance_ack).strip().lower() in ("yes", "true", "1", "ev", "بھی") if sd_encumbrance_ack else False

                    evidence[f"encumbrance_{sd['doc_id']}_{fard['doc_id']}"] = {
                        "fard_encumbrance": fard_encumbrance,
                        "fard_encumbrance_details": fard_encumbrance_details,
                        "sale_deed_acknowledged": sd_encumbrance_ack,
                        "sale_deed_encumbrance_details": sd_encumbrance_details,
                        "fard_has_encumbrance": fard_has_encumbrance,
                        "sale_deed_acknowledges": sd_acknowledges,
                    }

                    if fard_has_encumbrance and not sd_acknowledges:
                        has_issue = True

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_04,
                status="not_checked",
                details="Encumbrance fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_04,
            status="fail" if has_issue else "pass",
            details="Fard encumbrance not acknowledged in Sale Deed" if has_issue else "Encumbrance properly acknowledged",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.9 if not has_issue else 0.95,
            suggested_next_step="Add encumbrance acknowledgment to Sale Deed" if has_issue else None
        )

    # BR-05: Area discrepancy (Mutation vs Sale Deed) - Medium severity
    def _eval_br_05(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Area in Mutation must match Sale Deed within tolerance."""
        from app.services.normalization.service import normalization_service

        sale_deeds = docs_by_type.get("sale_deed", [])
        mutations = docs_by_type.get("mutation", [])

        if not sale_deeds or not mutations:
            return RuleResult(
                rule_id=RuleID.BR_05,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Mutation"
            )

        tolerance = self.settings.business_rules.get("BR-05", {}).get("tolerance", 5.0)
        evidence = {}
        all_match = True
        fields_compared = []

        for sd in sale_deeds:
            sd_area_val = self._get_field(sd, "area_value")
            sd_area_unit = self._get_field(sd, "area_unit")

            for mut in mutations:
                mut_area_val = self._get_field(mut, "area_value")
                mut_area_unit = self._get_field(mut, "area_unit")

                if sd_area_val and sd_area_unit and mut_area_val and mut_area_unit:
                    fields_compared.extend(["area_value", "area_unit"])
                    try:
                        match, diff_pct = normalization_service.compare_areas(
                            float(sd_area_val), sd_area_unit,
                            float(mut_area_val), mut_area_unit,
                            tolerance_pct=tolerance
                        )
                        evidence[f"area_{sd['doc_id']}_{mut['doc_id']}"] = {
                            "sale_deed_area": f"{sd_area_val} {sd_area_unit}",
                            "mutation_area": f"{mut_area_val} {mut_area_unit}",
                            "difference_percent": diff_pct,
                            "tolerance_percent": tolerance,
                            "match": match,
                        }
                        if not match:
                            all_match = False
                    except (ValueError, TypeError) as e:
                        evidence[f"area_{sd['doc_id']}_{mut['doc_id']}"] = {
                            "error": f"Invalid area values: {e}",
                            "match": False,
                        }
                        all_match = False

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_05,
                status="not_checked",
                details="Required area fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_05,
            status="pass" if all_match else "fail",
            details=f"Area matches within {tolerance}% tolerance" if all_match else f"Area discrepancy between Sale Deed and Mutation (tolerance={tolerance}%)",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.9 if all_match else 0.85,
            suggested_next_step="Verify area measurements in both documents" if not all_match else None
        )

    # BR-06: Encumbrance acknowledgment missing (Sale Deed)
    def _eval_br_06(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Sale Deed must acknowledge any encumbrance found in Fard."""
        sale_deeds = docs_by_type.get("sale_deed", [])
        fards = docs_by_type.get("fard", [])

        if not sale_deeds or not fards:
            return RuleResult(
                rule_id=RuleID.BR_06,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Fard"
            )

        evidence = {}
        has_issue = False
        fields_compared = []

        for sd in sale_deeds:
            for fard in fards:
                fard_encumbrance = self._get_field(fard, "encumbrance")
                sd_encumbrance_ack = self._get_field(sd, "encumbrance_acknowledged")

                if fard_encumbrance:
                    fields_compared.extend(["encumbrance", "encumbrance_acknowledged"])
                    fard_has_encumbrance = str(fard_encumbrance).strip().lower() in ("yes", "true", "1", "ev", "بھی")
                    sd_acknowledges = str(sd_encumbrance_ack).strip().lower() in ("yes", "true", "1", "ev", "بھی") if sd_encumbrance_ack else False

                    evidence[f"encumbrance_ack_{sd['doc_id']}_{fard['doc_id']}"] = {
                        "fard_encumbrance": fard_encumbrance,
                        "sale_deed_acknowledged": sd_encumbrance_ack,
                        "fard_has_encumbrance": fard_has_encumbrance,
                        "sale_deed_acknowledges": sd_acknowledges,
                    }

                    if fard_has_encumbrance and not sd_acknowledges:
                        has_issue = True

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_06,
                status="not_checked",
                details="Encumbrance fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_06,
            status="fail" if has_issue else "pass",
            details="Sale Deed missing encumbrance acknowledgment" if has_issue else "Encumbrance acknowledged in Sale Deed",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.9,
            suggested_next_step="Add encumbrance acknowledgment clause to Sale Deed" if has_issue else None
        )

    # BR-07: Date order violation (Mutation/NOC dates vs Sale Deed registration)
    def _eval_br_07(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Mutation/NOC dates must be before Sale Deed registration date."""
        if not self.settings.matching.date_order_check_enabled:
            return RuleResult(
                rule_id=RuleID.BR_07,
                status="not_checked",
                details="Date order check disabled in settings"
            )

        sale_deeds = docs_by_type.get("sale_deed", [])
        mutations = docs_by_type.get("mutation", [])
        nocs = docs_by_type.get("noc", [])

        if not sale_deeds or (not mutations and not nocs):
            return RuleResult(
                rule_id=RuleID.BR_07,
                status="not_checked",
                details="Required documents missing: need Sale Deed and Mutation/NOC"
            )

        evidence = {}
        has_issue = False
        fields_compared = []

        for sd in sale_deeds:
            sd_reg_date = self._get_field(sd, "registration_date")
            if not sd_reg_date:
                continue

            try:
                sd_date = date.fromisoformat(str(sd_reg_date))
            except (ValueError, TypeError):
                continue

            # Check mutations
            for mut in mutations:
                mut_date = self._get_field(mut, "mutation_date")
                if mut_date:
                    fields_compared.extend(["registration_date", "mutation_date"])
                    try:
                        mut_dt = date.fromisoformat(str(mut_date))
                        evidence[f"date_mut_{sd['doc_id']}_{mut['doc_id']}"] = {
                            "sale_deed_registration": sd_reg_date,
                            "mutation_date": mut_date,
                            "mutation_before_sale": mut_dt <= sd_date,
                        }
                        if mut_dt > sd_date:
                            has_issue = True
                    except (ValueError, TypeError):
                        pass

            # Check NOCs
            for noc in nocs:
                noc_date = self._get_field(noc, "noc_date")
                if noc_date:
                    fields_compared.extend(["registration_date", "noc_date"])
                    try:
                        noc_dt = date.fromisoformat(str(noc_date))
                        evidence[f"date_noc_{sd['doc_id']}_{noc['doc_id']}"] = {
                            "sale_deed_registration": sd_reg_date,
                            "noc_date": noc_date,
                            "noc_before_sale": noc_dt <= sd_date,
                        }
                        if noc_dt > sd_date:
                            has_issue = True
                    except (ValueError, TypeError):
                        pass

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_07,
                status="not_checked",
                details="Required date fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_07,
            status="fail" if has_issue else "pass",
            details="Mutation/NOC date after Sale Deed registration" if has_issue else "All dates in correct chronological order",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.9,
            suggested_next_step="Verify date sequence across documents" if has_issue else None
        )

    # BR-08: Duplicate document type
    def _eval_br_08(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Multiple documents of the same type may indicate conflict."""
        evidence = {}
        has_duplicates = False
        fields_compared = ["doc_type"]

        for doc_type, docs in docs_by_type.items():
            if len(docs) > 1:
                has_duplicates = True
                evidence[f"duplicate_{doc_type}"] = {
                    "doc_type": doc_type,
                    "count": len(docs),
                    "doc_ids": [d["doc_id"] for d in docs],
                }

        return RuleResult(
            rule_id=RuleID.BR_08,
            status="fail" if has_duplicates else "pass",
            details="Multiple documents of same type found" if has_duplicates else "No duplicate document types",
            fields_compared=fields_compared,
            evidence=evidence,
            confidence=0.8,
            suggested_next_step="Review duplicate documents for conflicts" if has_duplicates else None
        )

    # BR-09: Required document missing (check from society KB)
    def _eval_br_09(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Check if all required documents per society are present."""
        # Default required documents
        required_docs = {"sale_deed", "fard"}

        # Add mutation and noc as typically required
        required_docs.add("mutation")
        required_docs.add("noc")

        present_types = set(docs_by_type.keys())
        missing = required_docs - present_types

        evidence = {
            "required_documents": list(required_docs),
            "present_documents": list(present_types),
            "missing_documents": list(missing),
        }

        return RuleResult(
            rule_id=RuleID.BR_09,
            status="fail" if missing else "pass",
            details=f"Missing required documents: {', '.join(missing)}" if missing else "All required documents present",
            fields_compared=["doc_type"],
            evidence=evidence,
            confidence=1.0 if not missing else 0.9,
            suggested_next_step=f"Upload missing documents: {', '.join(missing)}" if missing else None
        )

    # BR-10: Plot/Khasra mismatch
    def _eval_br_10(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Plot and Khasra numbers must match across all documents."""
        from app.services.normalization.service import normalization_service

        threshold = self.settings.business_rules.get("BR-10", {}).get("fuzzy_threshold", 0.90)

        all_docs = []
        for docs in docs_by_type.values():
            all_docs.extend(docs)

        if len(all_docs) < 2:
            return RuleResult(
                rule_id=RuleID.BR_10,
                status="not_checked",
                details="Need at least 2 documents to compare plot/khasra"
            )

        evidence = {}
        has_mismatch = False
        fields_compared = []

        # Compare plot numbers
        plot_values = [(d["doc_id"], self._get_field(d, "plot_no")) for d in all_docs if self._get_field(d, "plot_no")]
        for i, (doc_id1, plot1) in enumerate(plot_values):
            for doc_id2, plot2 in plot_values[i+1:]:
                fields_compared.append("plot_no")
                match, sim = normalization_service.compare_plots(plot1, plot2)
                evidence[f"plot_{doc_id1}_{doc_id2}"] = {
                    "doc1": {"doc_id": doc_id1, "plot": plot1},
                    "doc2": {"doc_id": doc_id2, "plot": plot2},
                    "similarity": sim,
                    "match": match,
                }
                if not match:
                    has_mismatch = True

        # Compare khasra numbers
        khasra_values = [(d["doc_id"], self._get_field(d, "khasra_no")) for d in all_docs if self._get_field(d, "khasra_no")]
        for i, (doc_id1, khasra1) in enumerate(khasra_values):
            for doc_id2, khasra2 in khasra_values[i+1:]:
                fields_compared.append("khasra_no")
                match, sim = normalization_service.compare_khasras(khasra1, khasra2)
                evidence[f"khasra_{doc_id1}_{doc_id2}"] = {
                    "doc1": {"doc_id": doc_id1, "khasra": khasra1},
                    "doc2": {"doc_id": doc_id2, "khasra": khasra2},
                    "similarity": sim,
                    "match": match,
                }
                if not match:
                    has_mismatch = True

        if not fields_compared:
            return RuleResult(
                rule_id=RuleID.BR_10,
                status="not_checked",
                details="Plot/Khasra fields missing in documents"
            )

        return RuleResult(
            rule_id=RuleID.BR_10,
            status="fail" if has_mismatch else "pass",
            details="Plot/Khasra mismatch across documents" if has_mismatch else "Plot/Khasra numbers match across all documents",
            fields_compared=list(set(fields_compared)),
            evidence=evidence,
            confidence=0.9 if not has_mismatch else 0.95,
            suggested_next_step="Verify plot and khasra numbers in all documents" if has_mismatch else None
        )

    # BR-11: Low confidence extraction
    def _eval_br_11(self, context: RuleEvaluationContext, docs_by_type: dict) -> RuleResult:
        """Flag fields extracted with confidence below threshold."""
        threshold = self.settings.business_rules.get("BR-11", {}).get("confidence_threshold", 0.75)

        evidence = {}
        low_confidence_fields = []
        fields_compared = []

        for doc in context.documents:
            doc_id = doc["doc_id"]
            confidences = doc.get("confidences", {})
            for field_name, conf in confidences.items():
                fields_compared.append(field_name)
                if conf < threshold:
                    low_confidence_fields.append({
                        "doc_id": doc_id,
                        "field": field_name,
                        "confidence": conf,
                        "threshold": threshold,
                    })

        evidence["low_confidence_fields"] = low_confidence_fields
        evidence["threshold"] = threshold
        evidence["total_fields_checked"] = len(fields_compared)

        return RuleResult(
            rule_id=RuleID.BR_11,
            status="fail" if low_confidence_fields else "pass",
            details=f"{len(low_confidence_fields)} fields below confidence threshold ({threshold})" if low_confidence_fields else "All fields meet confidence threshold",
            fields_compared=list(set(fields_compared)),
            evidence=evidence,
            confidence=0.8,
            suggested_next_step="Review and manually verify low-confidence fields" if low_confidence_fields else None
        )


# Utility function to get all rule definitions
def get_all_rule_definitions() -> list[RuleDefinition]:
    """Get all rule definitions."""
    return list(RULE_DEFINITIONS.values())
