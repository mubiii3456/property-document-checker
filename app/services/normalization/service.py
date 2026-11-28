"""Normalization service - orchestrates all normalizers."""
from dataclasses import dataclass, field
from typing import Any

from app.services.normalization.area import AreaConversionResult, area_converter
from app.services.normalization.dates import date_parser
from app.services.normalization.names import name_normalizer
from app.services.normalization.plot_khasra import plot_khasra_normalizer
from app.services.normalization.urdu_digits import urdu_digit_converter


@dataclass
class NormalizedRecord:
    """Fully normalized extracted record."""
    doc_id: str
    doc_type: str
    fields: dict[str, Any] = field(default_factory=dict)
    normalized_fields: dict[str, Any] = field(default_factory=dict)
    confidence_scores: dict[str, float] = field(default_factory=dict)


class NormalizationService:
    """
    Apply all normalizations to extracted fields.

    FR-NM-1: Convert Urdu digits to ASCII
    FR-NM-2: Normalize names (honorifics, fuzzy matching)
    FR-NM-3: Convert area units to standard (sqm)
    FR-NM-4: Parse dates to ISO 8601
    FR-NM-5: Normalize plot/khasra numbers
    """

    # Fields that need specific normalization
    NAME_FIELDS = {
        "seller_name", "seller_father_name", "buyer_name", "buyer_father_name",
        "owner_name", "owner_father_name", "previous_owner", "new_owner"
    }

    AREA_VALUE_FIELDS = {"area_value"}
    AREA_UNIT_FIELDS = {"area_unit"}

    DATE_FIELDS = {
        "registration_date", "fard_date", "mutation_date", "noc_date"
    }

    PLOT_FIELDS = {"plot_no"}
    KHASRA_FIELDS = {"khasra_no"}
    KHATA_FIELDS = {"khata_no"}
    KHEWAT_FIELDS = {"khewat_no"}

    def __init__(self):
        self.urdu_digits = urdu_digit_converter
        self.names = name_normalizer
        self.area = area_converter
        self.dates = date_parser
        self.plot_khasra = plot_khasra_normalizer

    def normalize_record(self, doc_id: str, doc_type: str,
                         fields: dict[str, Any],
                         confidences: dict[str, float]) -> NormalizedRecord:
        """
        Normalize all fields in an extracted record.

        Args:
            doc_id: Document ID
            doc_type: Document type
            fields: Extracted fields (field_name -> value)
            confidences: Confidence scores (field_name -> confidence)

        Returns:
            NormalizedRecord with normalized fields
        """
        normalized_fields = {}
        norm_confidences = {}

        for field_name, value in fields.items():
            confidence = confidences.get(field_name, 0.0)

            # Apply Urdu digit conversion first (for all string fields)
            if isinstance(value, str):
                value = self.urdu_digits.convert(value)

            # Apply field-specific normalization
            normalized_value, norm_confidence = self._normalize_field(field_name, value)

            normalized_fields[field_name] = normalized_value
            # Use minimum of extraction confidence and normalization confidence
            norm_confidences[field_name] = min(confidence, norm_confidence)

        return NormalizedRecord(
            doc_id=doc_id,
            doc_type=doc_type,
            fields=fields,
            normalized_fields=normalized_fields,
            confidence_scores=norm_confidences
        )

    def _normalize_field(self, field_name: str, value: Any) -> tuple[Any, float]:
        """Normalize a single field based on its type."""
        if value is None:
            return None, 1.0

        # Name fields
        if field_name in self.NAME_FIELDS:
            if isinstance(value, str):
                normalized = self.names.normalize(value)
                return normalized, 0.9 if normalized else 0.3

        # Area value + unit (need both for conversion)
        if field_name in self.AREA_VALUE_FIELDS:
            # Will be handled with area_unit together
            return value, 0.8

        if field_name in self.AREA_UNIT_FIELDS:
            # Will be handled with area_value together
            return value, 0.8

        # Date fields
        if field_name in self.DATE_FIELDS:
            if isinstance(value, str):
                parsed = self.dates.parse_any(value)
                if parsed:
                    return parsed.iso_date, parsed.confidence
                # Try to parse as ISO already
                try:
                    from datetime import date
                    date.fromisoformat(value)
                    return value, 0.9
                except ValueError:
                    pass
            return value, 0.3

        # Plot number
        if field_name in self.PLOT_FIELDS:
            if isinstance(value, str):
                normalized = self.plot_khasra.normalize_plot(value)
                return normalized.normalized, normalized.confidence

        # Khasra number
        if field_name in self.KHASRA_FIELDS:
            if isinstance(value, str):
                normalized = self.plot_khasra.normalize_khasra(value)
                return normalized.normalized, normalized.confidence

        # Khata number
        if field_name in self.KHATA_FIELDS:
            if isinstance(value, str):
                normalized = self.plot_khasra.normalize_khata(value)
                return normalized.normalized, normalized.confidence

        # Khewat number
        if field_name in self.KHEWAT_FIELDS:
            if isinstance(value, str):
                normalized = self.plot_khasra.normalize_khewat(value)
                return normalized.normalized, normalized.confidence

        # Default: return as-is
        return value, 0.8

    def normalize_area_pair(self, area_value: Any, area_unit: Any) -> AreaConversionResult | None:
        """
        Normalize area value and unit together to square meters.

        Args:
            area_value: Numeric area value
            area_unit: Unit string

        Returns:
            AreaConversionResult or None
        """
        if area_value is None or area_unit is None:
            return None

        try:
            val = float(area_value)
            unit = str(area_unit)
            return self.area.to_sqm(val, unit)
        except (ValueError, TypeError):
            return None

    def compare_names(self, name1: str | None, name2: str | None,
                      threshold: float = 0.85) -> tuple[bool, float]:
        """
        Compare two names for matching.

        Returns:
            (is_match, similarity_score)
        """
        return self.names.are_same_person(name1, name2, threshold), self.names.similarity(name1, name2)

    def compare_areas(self, val1: float, unit1: str, val2: float, unit2: str,
                      tolerance_pct: float = None) -> tuple[bool, float]:
        """
        Compare two areas for matching.

        Returns:
            (is_match, difference_percentage)
        """
        return self.area.are_areas_equal(val1, unit1, val2, unit2, tolerance_pct)

    def compare_plots(self, plot1: str | None, plot2: str | None) -> tuple[bool, float]:
        """Compare two plot numbers."""
        return self.plot_khasra.compare_plots(plot1, plot2)

    def compare_khasras(self, khasra1: str | None, khasra2: str | None) -> tuple[bool, float]:
        """Compare two khasra numbers."""
        return self.plot_khasra.compare_khasras(khasra1, khasra2)


# Global instance
normalization_service = NormalizationService()
