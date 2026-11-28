"""Urdu digit converter - converts Urdu/Arabic-Indic digits to ASCII."""
import re

from app.core.logging import logger


class UrduDigitConverter:
    """
    Convert Urdu/Arabic-Indic digits (٠١٢٣٤٥٦٧٨٩) to ASCII (0123456789).

    FR-NM-1: Convert Urdu digits to ASCII for consistent processing.
    """

    # Urdu/Arabic-Indic digits
    URDU_DIGITS = "٠١٢٣٤٥٦٧٨٩"
    # Extended Arabic-Indic digits (used in some regions)
    ARABIC_INDIC_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
    ASCII_DIGITS = "0123456789"

    def __init__(self):
        # Build translation table
        self._translation_table = str.maketrans(
            self.URDU_DIGITS + self.ARABIC_INDIC_DIGITS,
            self.ASCII_DIGITS + self.ASCII_DIGITS
        )
        # Regex to find any Urdu/Arabic digits
        self._urdu_digit_pattern = re.compile(f"[{re.escape(self.URDU_DIGITS + self.ARABIC_INDIC_DIGITS)}]")

    def convert(self, text: str) -> str:
        """
        Convert all Urdu/Arabic digits in text to ASCII.

        Args:
            text: Input text possibly containing Urdu digits

        Returns:
            Text with all digits converted to ASCII
        """
        if not text:
            return text
        return text.translate(self._translation_table)

    def has_urdu_digits(self, text: str) -> bool:
        """Check if text contains any Urdu/Arabic digits."""
        if not text:
            return False
        return bool(self._urdu_digit_pattern.search(text))

    def convert_field(self, field_name: str, value: any) -> any:
        """
        Convert Urdu digits in a field value if it's a string.

        Args:
            field_name: Name of the field (for logging)
            value: Field value (string, number, or None)

        Returns:
            Converted value
        """
        if value is None:
            return None
        if isinstance(value, str):
            if self.has_urdu_digits(value):
                converted = self.convert(value)
                logger.debug(f"Converted Urdu digits in {field_name}: {value} -> {converted}")
                return converted
        return value

    def extract_numbers(self, text: str) -> list[int]:
        """Extract all numbers from text after converting Urdu digits."""
        converted = self.convert(text)
        return [int(n) for n in re.findall(r'\d+', converted)]


# Global instance
urdu_digit_converter = UrduDigitConverter()
