"""Date parser - parses dates in multiple formats (Gregorian, Hijri)."""
import re
from dataclasses import dataclass
from datetime import date

from app.core.logging import logger


@dataclass
class ParsedDate:
    """Result of date parsing."""
    iso_date: str  # YYYY-MM-DD
    original: str
    format_used: str
    calendar: str  # "gregorian" or "hijri"
    confidence: float


class DateParser:
    """
    Parse dates in multiple formats.

    FR-NM-4: Parse dates (DD/MM/YYYY, YYYY-MM-DD, Hijri, Urdu months).
    """

    # Urdu month names
    URDU_MONTHS = {
        'محرم': 1, 'محرم الحرام': 1,
        'صفر': 2, 'صفر المظفر': 2,
        'ربیع الاول': 3, 'ربیع الاول': 3, 'ربیع الانور': 3,
        'ربیع الثانی': 4, 'ربیع الثاني': 4,
        'جمادی الاول': 5, 'جمادی الأولی': 5,
        'جمادی الثانی': 6, 'جمادی الآخر': 6,
        'رجب': 7, 'رجب المرجب': 7,
        'شعبان': 8, 'شعبان المعظم': 8,
        'رمضان': 9, 'رمضان المبارک': 9,
        'شوال': 10, 'شوال المکرم': 10,
        'ذوالقعدہ': 11, 'ذو القعدہ': 11,
        'ذوالحجہ': 12, 'ذو الحجة': 12,
    }

    # English month names
    ENGLISH_MONTHS = {
        'january': 1, 'jan': 1,
        'february': 2, 'feb': 2,
        'march': 3, 'mar': 3,
        'april': 4, 'apr': 4,
        'may': 5,
        'june': 6, 'jun': 6,
        'july': 7, 'jul': 7,
        'august': 8, 'aug': 8,
        'september': 9, 'sep': 9, 'sept': 9,
        'october': 10, 'oct': 10,
        'november': 11, 'nov': 11,
        'december': 12, 'dec': 12,
    }

    def __init__(self):
        # Date patterns
        self._patterns = [
            # DD/MM/YYYY or DD-MM-YYYY
            (re.compile(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b'), 'DD/MM/YYYY'),
            # DD/MM/YY or DD-MM-YY
            (re.compile(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2})\b'), 'DD/MM/YY'),
            # YYYY/MM/DD or YYYY-MM-DD
            (re.compile(r'\b(\d{4})[/-](\d{1,2})[/-](\d{1,2})\b'), 'YYYY/MM/DD'),
            # D Month YYYY (English)
            (re.compile(r'\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b'), 'D Month YYYY'),
            # Month D, YYYY (English)
            (re.compile(r'\b([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})\b'), 'Month D, YYYY'),
            # Urdu: D Month YYYY
            (re.compile(r'\b(\d{1,2})\s+([؀-ۿ\s]+)\s+(\d{4})\b'), 'D Month YYYY (Urdu)'),
        ]

    def parse(self, text: str) -> ParsedDate | None:
        """
        Parse date from text.

        Args:
            text: Text containing a date

        Returns:
            ParsedDate or None
        """
        if not text:
            return None

        text = text.strip()

        # Try each pattern
        for pattern, fmt_name in self._patterns:
            match = pattern.search(text)
            if match:
                result = self._parse_match(match, fmt_name, text)
                if result:
                    return result

        return None

    def _parse_match(self, match: re.Match, fmt_name: str, original: str) -> ParsedDate | None:
        """Parse a regex match into a date."""
        try:
            groups = match.groups()

            if fmt_name in ('DD/MM/YYYY', 'DD/MM/YY'):
                day, month, year = int(groups[0]), int(groups[1]), int(groups[2])
                if fmt_name == 'DD/MM/YY':
                    year = 2000 + year if year < 50 else 1900 + year
                return self._make_gregorian(day, month, year, original, fmt_name)

            elif fmt_name == 'YYYY/MM/DD':
                year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
                return self._make_gregorian(day, month, year, original, fmt_name)

            elif fmt_name == 'D Month YYYY':
                day = int(groups[0])
                month_str = groups[1].strip().lower()
                year = int(groups[2])
                month = self._parse_month(month_str)
                if month:
                    return self._make_gregorian(day, month, year, original, fmt_name)

            elif fmt_name == 'Month D, YYYY':
                month_str = groups[0].strip().lower()
                day = int(groups[1])
                year = int(groups[2])
                month = self._parse_month(month_str)
                if month:
                    return self._make_gregorian(day, month, year, original, fmt_name)

            elif fmt_name == 'D Month YYYY (Urdu)':
                day = int(groups[0])
                month_str = groups[1].strip()
                year = int(groups[2])
                month = self.URDU_MONTHS.get(month_str)
                if month:
                    return self._make_gregorian(day, month, year, original, fmt_name)

        except (ValueError, IndexError) as e:
            logger.debug(f"Date parse error for {fmt_name}: {e}")

        return None

    def _parse_month(self, month_str: str) -> int | None:
        """Parse month from string (English)."""
        month_str = month_str.lower().strip()
        return self.ENGLISH_MONTHS.get(month_str)

    def _make_gregorian(self, day: int, month: int, year: int,
                        original: str, fmt_name: str) -> ParsedDate | None:
        """Create ParsedDate from Gregorian components."""
        try:
            # Validate date
            dt = date(year, month, day)
            return ParsedDate(
                iso_date=dt.isoformat(),
                original=original,
                format_used=fmt_name,
                calendar="gregorian",
                confidence=0.9
            )
        except ValueError:
            return None

    def parse_hijri(self, text: str) -> ParsedDate | None:
        """
        Parse Hijri date (requires hijri-converter library).
        Falls back to returning None if not available.
        """
        try:
            from hijri_converter import Hijri
        except ImportError:
            logger.warning("hijri-converter not installed, skipping Hijri parsing")
            return None

        # Pattern: DD Month YYYY (Hijri) with Urdu months
        pattern = re.compile(r'\b(\d{1,2})\s+([؀-ۿ\s]+)\s+(\d{4})\s*(?:ہجری|ھجری|hijri)?\b', re.IGNORECASE)
        match = pattern.search(text)
        if match:
            try:
                day = int(match.group(1))
                month_str = match.group(2).strip()
                year = int(match.group(3))

                month = self.URDU_MONTHS.get(month_str)
                if month:
                    hijri = Hijri(year, month, day)
                    gregorian = hijri.to_gregorian()
                    return ParsedDate(
                        iso_date=date(gregorian.year, gregorian.month, gregorian.day).isoformat(),
                        original=match.group(0),
                        format_used="Hijri (Urdu)",
                        calendar="hijri",
                        confidence=0.85
                    )
            except Exception as e:
                logger.debug(f"Hijri parse error: {e}")

        return None

    def parse_any(self, text: str) -> ParsedDate | None:
        """
        Try all parsing methods (Gregorian + Hijri).

        Args:
            text: Text containing date

        Returns:
            Best ParsedDate or None
        """
        # Try Gregorian first
        result = self.parse(text)
        if result:
            return result

        # Try Hijri
        return self.parse_hijri(text)

    def extract_all_dates(self, text: str) -> list[ParsedDate]:
        """Extract all dates from text."""
        dates = []
        for pattern, fmt_name in self._patterns:
            for match in pattern.finditer(text):
                result = self._parse_match(match, fmt_name, text)
                if result:
                    dates.append(result)
        return dates


# Global instance
date_parser = DateParser()
