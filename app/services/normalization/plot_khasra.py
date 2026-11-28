"""Plot/Khasra normalizer - standardizes plot and khasra numbers."""
import re
from dataclasses import dataclass


@dataclass
class NormalizedIdentifier:
    """Result of plot/khasra normalization."""
    normalized: str
    original: str
    components: list[str]
    confidence: float


class PlotKhasraNormalizer:
    """
    Normalize plot numbers and khasra numbers for matching.

    FR-NM-5: Standardize plot/khasra numbers (separators, case, spacing).
    """

    def __init__(self):
        # Separators to normalize
        self._separators = ['/', '-', '\\', '|', ':', '#', '.', ' ']

    def normalize_plot(self, plot_no: str | None) -> NormalizedIdentifier:
        """
        Normalize plot number.

        Standardizes:
        - Case (uppercase)
        - Separators (use hyphen)
        - Spacing (remove extra)
        - Leading zeros in numeric parts

        Args:
            plot_no: Raw plot number (e.g., "45-A", "45/A", " 45 - A ")

        Returns:
            NormalizedIdentifier
        """
        if not plot_no:
            return NormalizedIdentifier("", "", [], 0.0)

        original = str(plot_no).strip()

        # Uppercase
        normalized = original.upper()

        # Replace all separators with hyphen
        for sep in self._separators:
            normalized = normalized.replace(sep, '-')

        # Collapse multiple hyphens
        normalized = re.sub(r'-+', '-', normalized)

        # Remove leading/trailing hyphens
        normalized = normalized.strip('-')

        # Split into components for comparison
        components = [c for c in normalized.split('-') if c]

        # Normalize numeric components (remove leading zeros)
        norm_components = []
        for comp in components:
            # Handle pure digits
            if comp.isdigit():
                norm_components.append(str(int(comp)))
            # Handle alphanumeric starting with digits (e.g., "00A" -> "A", "045B" -> "45B")
            elif re.match(r'^\d+[A-Za-z]', comp):
                # Remove ALL leading zeros from the component
                # "00A" -> "A", "045B" -> "45B"
                norm_components.append(comp.lstrip('0'))
            else:
                norm_components.append(comp)

        final_normalized = '-'.join(norm_components)

        return NormalizedIdentifier(
            normalized=final_normalized,
            original=original,
            components=norm_components,
            confidence=0.95
        )

    def normalize_khasra(self, khasra_no: str | None) -> NormalizedIdentifier:
        """
        Normalize khasra number.

        Khasra numbers are typically numeric with slashes (e.g., "12/3/4", "12-3-4").
        Standardizes to forward slash separator.

        Args:
            khasra_no: Raw khasra number

        Returns:
            NormalizedIdentifier
        """
        if not khasra_no:
            return NormalizedIdentifier("", "", [], 0.0)

        original = str(khasra_no).strip()

        # Replace all separators with forward slash
        normalized = original
        for sep in ['-', '\\', '|', ':', '#', '.', ' ']:
            normalized = normalized.replace(sep, '/')

        # Collapse multiple slashes
        normalized = re.sub(r'/+', '/', normalized)

        # Remove leading/trailing slashes
        normalized = normalized.strip('/')

        # Split into components
        components = [c for c in normalized.split('/') if c]

        # Normalize numeric components
        norm_components = []
        for comp in components:
            if comp.isdigit():
                norm_components.append(str(int(comp)))
            else:
                norm_components.append(comp.upper())

        final_normalized = '/'.join(norm_components)

        return NormalizedIdentifier(
            normalized=final_normalized,
            original=original,
            components=norm_components,
            confidence=0.95
        )

    def normalize_khata(self, khata_no: str | None) -> NormalizedIdentifier:
        """Normalize khata number (similar to khasra)."""
        return self.normalize_khasra(khata_no)

    def normalize_khewat(self, khewat_no: str | None) -> NormalizedIdentifier:
        """Normalize khewat number (similar to khasra)."""
        return self.normalize_khasra(khewat_no)

    def compare_plots(self, plot1: str | None, plot2: str | None) -> tuple[bool, float]:
        """
        Compare two plot numbers for equality.

        Returns:
            (is_match, similarity_score)
        """
        norm1 = self.normalize_plot(plot1)
        norm2 = self.normalize_plot(plot2)

        if not norm1.normalized or not norm2.normalized:
            return False, 0.0

        # Exact match
        if norm1.normalized == norm2.normalized:
            return True, 1.0

        # Component-wise comparison
        return self._compare_components(norm1.components, norm2.components)

    def compare_khasras(self, khasra1: str | None, khasra2: str | None) -> tuple[bool, float]:
        """
        Compare two khasra numbers for equality.

        Returns:
            (is_match, similarity_score)
        """
        norm1 = self.normalize_khasra(khasra1)
        norm2 = self.normalize_khasra(khasra2)

        if not norm1.normalized or not norm2.normalized:
            return False, 0.0

        # Exact match
        if norm1.normalized == norm2.normalized:
            return True, 1.0

        # Component-wise comparison
        return self._compare_components(norm1.components, norm2.components)

    def _compare_components(self, comps1: list[str], comps2: list[str]) -> tuple[bool, float]:
        """Compare component lists."""
        if not comps1 or not comps2:
            return False, 0.0

        # If different number of components, partial match
        min_len = min(len(comps1), len(comps2))
        matches = sum(1 for i in range(min_len) if comps1[i] == comps2[i])

        similarity = matches / max(len(comps1), len(comps2))
        is_match = similarity >= 0.8  # 80% component match

        return is_match, similarity

    def extract_from_text(self, text: str) -> list[tuple[str, str]]:
        """
        Extract potential plot/khasra numbers from text.

        Returns:
            List of (type, value) tuples
        """
        results = []

        # Plot patterns
        plot_pattern = re.compile(r'\b(?:plot|پلاٹ)\s*[#:/-]?\s*([A-Za-z0-9/-]+)', re.IGNORECASE)
        for match in plot_pattern.finditer(text):
            results.append(('plot', match.group(1)))

        # Khasra patterns
        khasra_pattern = re.compile(r'\b(?:khasra|کھسرہ)\s*[#:/-]?\s*([0-9/-]+)', re.IGNORECASE)
        for match in khasra_pattern.finditer(text):
            results.append(('khasra', match.group(1)))

        return results


# Global instance
plot_khasra_normalizer = PlotKhasraNormalizer()
