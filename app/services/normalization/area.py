"""Area unit converter - converts between area units."""
from dataclasses import dataclass

from app.config.settings import settings
from app.core.logging import logger


@dataclass
class AreaConversionResult:
    """Result of area conversion."""
    value_sqm: float  # Standard: square meters
    value_original: float
    unit_original: str
    confidence: float


class AreaConverter:
    """
    Convert area units to standard (square meters).

    FR-NM-3: Convert area units (marla, kanal, sqft, sqyd) to standard unit.
    Uses configurable conversion table from settings.
    """

    # Default conversion factors to square meters (from SRS config)
    DEFAULT_CONVERSIONS = {
        "marla": 25.2929,      # 1 marla = 25.2929 sqm (Pakistan standard)
        "kanal": 505.857,      # 1 kanal = 20 marla = 505.857 sqm
        "sqft": 0.092903,      # 1 sq ft = 0.092903 sqm
        "sqyd": 0.836127,      # 1 sq yd = 9 sq ft = 0.836127 sqm
        "sqm": 1.0,            # Square meter (base)
        "square feet": 0.092903,
        "square foot": 0.092903,
        "square yards": 0.836127,
        "square yard": 0.836127,
        "square meter": 1.0,
        "square meters": 1.0,
    }

    # Urdu unit names
    URDU_UNITS = {
        "مرلا": "marla",
        "کینال": "kanal",
        "مربع فٹ": "sqft",
        "مربع गज": "sqyd",
        "مربع میٹر": "sqm",
    }

    def __init__(self):
        # Load from settings if available
        self._conversions = self.DEFAULT_CONVERSIONS.copy()
        self._load_from_settings()

    def _load_from_settings(self):
        """Load conversion table from settings."""
        try:
            # Settings has unit_conversion at top level (sqft per unit)
            # Convert to sqm per unit (1 sqft = 0.092903 sqm)
            if hasattr(settings, 'unit_conversion'):
                for unit, factor in settings.unit_conversion.items():
                    self._conversions[unit.lower()] = float(factor) * 0.092903
        except Exception as e:
            logger.warning(f"Could not load unit conversions from settings: {e}")

    def normalize_unit(self, unit: str) -> str:
        """Normalize unit name to standard key."""
        if not unit:
            return "sqm"

        unit_lower = unit.lower().strip()

        # Check Urdu units
        for urdu, std in self.URDU_UNITS.items():
            if urdu in unit_lower:
                return std

        # Check direct matches
        for key in self._conversions:
            if key in unit_lower:
                return key

        # Default
        logger.warning(f"Unknown area unit: {unit}, defaulting to sqm")
        return "sqm"

    def to_sqm(self, value: float, unit: str) -> AreaConversionResult:
        """
        Convert area value to square meters.

        Args:
            value: Area value
            unit: Unit (marla, kanal, sqft, sqyd, sqm, etc.)

        Returns:
            AreaConversionResult with value in sqm
        """
        norm_unit = self.normalize_unit(unit)
        factor = self._conversions.get(norm_unit, 1.0)

        value_sqm = value * factor

        return AreaConversionResult(
            value_sqm=value_sqm,
            value_original=value,
            unit_original=norm_unit,
            confidence=0.9 if norm_unit in self._conversions else 0.3
        )

    def from_sqm(self, value_sqm: float, target_unit: str) -> float:
        """
        Convert from square meters to target unit.

        Args:
            value_sqm: Value in square meters
            target_unit: Target unit

        Returns:
            Value in target unit
        """
        norm_unit = self.normalize_unit(target_unit)
        factor = self._conversions.get(norm_unit, 1.0)
        return value_sqm / factor

    def convert(self, value: float, from_unit: str, to_unit: str) -> float:
        """Convert between any two units."""
        sqm = self.to_sqm(value, from_unit).value_sqm
        return self.from_sqm(sqm, to_unit)

    def are_areas_equal(self, val1: float, unit1: str, val2: float, unit2: str,
                        tolerance_pct: float = None) -> tuple[bool, float]:
        """
        Compare two areas for equality within tolerance.

        Args:
            val1: First value
            unit1: First unit
            val2: Second value
            unit2: Second unit
            tolerance_pct: Tolerance percentage (from settings if None)

        Returns:
            (is_equal, difference_percentage)
        """
        if tolerance_pct is None:
            tolerance_pct = settings.matching.area_tolerance_percent

        sqm1 = self.to_sqm(val1, unit1).value_sqm
        sqm2 = self.to_sqm(val2, unit2).value_sqm

        if sqm1 == 0 and sqm2 == 0:
            return True, 0.0
        if sqm1 == 0 or sqm2 == 0:
            return False, 100.0

        diff_pct = abs(sqm1 - sqm2) / max(sqm1, sqm2) * 100
        return diff_pct <= tolerance_pct, diff_pct

    def get_supported_units(self) -> list[str]:
        """Get list of supported units."""
        return list(self._conversions.keys())


# Global instance
area_converter = AreaConverter()
