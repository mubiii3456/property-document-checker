"""Name normalizer - normalizes person names for matching."""
import re
from difflib import SequenceMatcher


class NameNormalizer:
    """
    Normalize names for cross-document matching.

    FR-NM-2: Normalize names (remove honorifics, standardize spacing, fuzzy match).
    """

    # Honorifics to remove (English + Urdu)
    HONORIFICS = [
        # English
        "mr", "mrs", "ms", "miss", "dr", "prof", "sir", "madam",
        "mr.", "mrs.", "ms.", "dr.", "prof.",
        # Urdu
        "محبوب", "حاجی", "حاجی صاحب", "صاحب", "بی بی", "بیگم",
        "میں", "میر", "شیخ", "سید", "ملک", "چوہدری", "رائے", "قاضی",
        "حافظ", "قاری", "مولانا", "مفتی", "محدث", "پیر", "مخلوط",
        "بن", "بنت", "ابن",  # Also treat connectors as leading honorifics for removal
    ]

    # Common name connectors
    CONNECTORS = ["bin", "bint", "ibn", "بن", "بنت", "ابن", "son of", "daughter of", "s/o", "d/o", "بن", "بنت", "ابن"]

    def __init__(self):
        # Sort honorifics by length (longest first) for proper matching
        sorted_honorifics = sorted(self.HONORIFICS, key=len, reverse=True)
        # Compile honorific patterns (case-insensitive for English, exact for Urdu)
        honorific_alts = '|'.join(re.escape(h) for h in sorted_honorifics)
        self._honorific_pattern = re.compile(
            rf'^\s*(?:{honorific_alts})\s+',
            re.IGNORECASE
        )
        # Compile trailing honorific pattern
        self._trailing_honorific_pattern = re.compile(
            rf'\s+(?:{honorific_alts})\s*$',
            re.IGNORECASE
        )
        # Multiple spaces
        self._multi_space = re.compile(r'\s+')

        # Compile connector patterns for core name extraction
        sorted_connectors = sorted(self.CONNECTORS, key=len, reverse=True)
        connector_alts = '|'.join(re.escape(c) for c in sorted_connectors)
        self._connector_pattern = re.compile(
            rf'\s+(?:{connector_alts})\s+',
            re.IGNORECASE
        )

    def normalize(self, name: str | None) -> str | None:
        """
        Normalize a name for matching.

        Args:
            name: Raw name string

        Returns:
            Normalized name or None
        """
        if not name:
            return None

        # Convert to string and strip
        normalized = str(name).strip()

        # Remove leading honorifics
        normalized = self._honorific_pattern.sub('', normalized)

        # Remove trailing honorifics
        normalized = self._trailing_honorific_pattern.sub('', normalized)

        # Normalize whitespace
        normalized = self._multi_space.sub(' ', normalized).strip()

        # Title case for English names (but preserve Urdu)
        if self._is_latin_script(normalized):
            normalized = normalized.title()

        # Remove connector words for core name matching
        # But keep the full normalized version too
        return normalized if normalized else None

    def _is_latin_script(self, text: str) -> bool:
        """Check if text is primarily Latin script."""
        latin_chars = sum(1 for c in text if 'a' <= c.lower() <= 'z')
        total_letters = sum(1 for c in text if c.isalpha())
        return total_letters > 0 and latin_chars / total_letters > 0.5

    def get_core_name(self, name: str | None) -> str | None:
        """
        Get core name without connectors (bin, ibn, s/o, etc.) for matching.

        Args:
            name: Normalized name

        Returns:
            Core name for matching
        """
        if not name:
            return None

        normalized = self.normalize(name)
        if not normalized:
            return None

        # Split by connectors and take the first part (actual name)
        parts = self._connector_pattern.split(normalized)
        core = parts[0].strip()

        # Also try splitting on Urdu connectors explicitly
        if core == normalized:
            # No English connector found, try Urdu connectors manually
            for connector in [" بن ", " بنت ", " ابن ", "بن ", "بنت ", "ابن "]:
                if connector in normalized:
                    core = normalized.split(connector)[0].strip()
                    break

        return core if core else normalized

    def similarity(self, name1: str | None, name2: str | None) -> float:
        """
        Calculate similarity between two names (0.0 to 1.0).

        Uses normalized core names for comparison.

        Args:
            name1: First name
            name2: Second name

        Returns:
            Similarity score
        """
        if not name1 or not name2:
            return 0.0

        core1 = self.get_core_name(name1).lower()
        core2 = self.get_core_name(name2).lower()

        if not core1 or not core2:
            return 0.0

        # Exact match
        if core1 == core2:
            return 1.0

        # Sequence matcher for fuzzy matching
        return SequenceMatcher(None, core1, core2).ratio()

    def are_same_person(self, name1: str | None, name2: str | None, threshold: float = 0.85) -> bool:
        """
        Check if two names refer to the same person.

        Args:
            name1: First name
            name2: Second name
            threshold: Similarity threshold (default 0.85)

        Returns:
            True if likely same person
        """
        return self.similarity(name1, name2) >= threshold

    def normalize_father_name(self, name: str | None) -> str | None:
        """
        Normalize father's name (removes 'bin', 'ibn', 's/o' prefixes).

        Args:
            name: Father's name field

        Returns:
            Normalized father's name
        """
        if not name:
            return None

        normalized = self.normalize(name)
        if not normalized:
            return None

        # Remove leading connector words
        for connector in self.CONNECTORS:
            pattern = re.compile(rf'^\s*{re.escape(connector)}\s+', re.IGNORECASE)
            normalized = pattern.sub('', normalized)

        return normalized.strip() if normalized.strip() else None


# Global instance
name_normalizer = NameNormalizer()
