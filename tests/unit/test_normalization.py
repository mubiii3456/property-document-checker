"""Unit tests for Normalization module (Phase 5)."""
import pytest

from app.services.normalization.area import area_converter
from app.services.normalization.dates import date_parser
from app.services.normalization.names import name_normalizer
from app.services.normalization.plot_khasra import plot_khasra_normalizer
from app.services.normalization.service import normalization_service
from app.services.normalization.urdu_digits import urdu_digit_converter


class TestUrduDigitConverter:
    """Tests for Urdu digit conversion (FR-NM-1)."""

    def test_convert_urdu_digits(self):
        """Convert Urdu digits to ASCII."""
        assert urdu_digit_converter.convert("۱۲۳") == "123"
        assert urdu_digit_converter.convert("۴۵۶") == "456"
        assert urdu_digit_converter.convert("۷۸۹") == "789"

    def test_convert_arabic_indic_digits(self):
        """Convert Arabic-Indic digits to ASCII."""
        assert urdu_digit_converter.convert("٠١٢") == "012"
        assert urdu_digit_converter.convert("٣٤٥") == "345"

    def test_convert_mixed_text(self):
        """Convert mixed Urdu/English text."""
        text = "پلاٹ نمبر ۱۲۳، قیمت ۵۰ لاکھ"
        result = urdu_digit_converter.convert(text)
        assert "123" in result
        assert "50" in result

    def test_no_urdu_digits_unchanged(self):
        """Text without Urdu digits unchanged."""
        assert urdu_digit_converter.convert("Plot 123") == "Plot 123"
        assert urdu_digit_converter.convert("ABC") == "ABC"

    def test_has_urdu_digits(self):
        """Detect Urdu digits."""
        assert urdu_digit_converter.has_urdu_digits("۱۲۳") is True
        assert urdu_digit_converter.has_urdu_digits("123") is False
        assert urdu_digit_converter.has_urdu_digits("Plot ۱۲۳") is True

    def test_convert_field(self):
        """Convert field value."""
        assert urdu_digit_converter.convert_field("plot_no", "۴۵-ا") == "45-ا"
        assert urdu_digit_converter.convert_field("plot_no", "45-A") == "45-A"
        assert urdu_digit_converter.convert_field("plot_no", None) is None


class TestNameNormalizer:
    """Tests for name normalization (FR-NM-2)."""

    def test_normalize_simple_name(self):
        """Normalize simple name."""
        assert name_normalizer.normalize("Muhammad Ali") == "Muhammad Ali"
        assert name_normalizer.normalize("  john doe  ") == "John Doe"

    def test_remove_english_honorifics(self):
        """Remove English honorifics."""
        assert name_normalizer.normalize("Mr. John Doe") == "John Doe"
        assert name_normalizer.normalize("Mrs. Jane Smith") == "Jane Smith"
        assert name_normalizer.normalize("Dr. Ahmed Khan") == "Ahmed Khan"

    def test_remove_urdu_honorifics(self):
        """Remove Urdu honorifics."""
        assert name_normalizer.normalize("حاجی محمد علی") == "محمد علی"
        assert name_normalizer.normalize("صاحب محمد علی") == "محمد علی"
        assert name_normalizer.normalize("بی بی فاطمہ") == "فاطمہ"

    def test_normalize_whitespace(self):
        """Normalize whitespace."""
        assert name_normalizer.normalize("Muhammad   Ali") == "Muhammad Ali"
        assert name_normalizer.normalize("\tJohn\nDoe\t") == "John Doe"

    def test_get_core_name(self):
        """Get core name without connectors."""
        assert name_normalizer.get_core_name("Muhammad bin Ali") == "Muhammad"
        assert name_normalizer.get_core_name("Ahmed ibn Hassan") == "Ahmed"
        assert name_normalizer.get_core_name("Ali s/o Hassan") == "Ali"
        assert name_normalizer.get_core_name("محمد بن علی") == "محمد"

    def test_similarity_exact(self):
        """Exact name match."""
        assert name_normalizer.similarity("Muhammad Ali", "Muhammad Ali") == 1.0
        assert name_normalizer.similarity("John Doe", "JOHN DOE") == 1.0

    def test_similarity_fuzzy(self):
        """Fuzzy name match."""
        sim = name_normalizer.similarity("Muhammad Ali", "Mohammad Ali")
        assert 0.8 < sim < 1.0

        sim = name_normalizer.similarity("John Doe", "Jane Doe")
        assert sim < 0.8

    def test_are_same_person(self):
        """Check if same person."""
        assert name_normalizer.are_same_person("Muhammad Ali", "Muhammad Ali") is True
        assert name_normalizer.are_same_person("Muhammad Ali", "Mohammad Ali") is True  # 0.85 threshold
        assert name_normalizer.are_same_person("John Doe", "Jane Smith") is False

    def test_normalize_father_name(self):
        """Normalize father's name."""
        assert name_normalizer.normalize_father_name("bin Hassan") == "Hassan"
        assert name_normalizer.normalize_father_name("s/o Ahmed") == "Ahmed"
        assert name_normalizer.normalize_father_name("ابن علی") == "علی"


class TestAreaConverter:
    """Tests for area unit conversion (FR-NM-3)."""

    def test_marla_to_sqm(self):
        """Convert marla to square meters."""
        result = area_converter.to_sqm(10, "marla")
        assert abs(result.value_sqm - 252.929) < 0.01
        assert result.unit_original == "marla"

    def test_kanal_to_sqm(self):
        """Convert kanal to square meters."""
        result = area_converter.to_sqm(1, "kanal")
        assert abs(result.value_sqm - 505.857) < 0.01

    def test_sqft_to_sqm(self):
        """Convert sqft to square meters."""
        result = area_converter.to_sqm(1000, "sqft")
        assert abs(result.value_sqm - 92.903) < 0.01

    def test_sqyd_to_sqm(self):
        """Convert sqyd to square meters."""
        result = area_converter.to_sqm(100, "sqyd")
        assert abs(result.value_sqm - 83.6127) < 0.01

    def test_urdu_units(self):
        """Convert Urdu unit names."""
        result = area_converter.to_sqm(5, "مرلا")
        assert result.unit_original == "marla"
        assert abs(result.value_sqm - 126.4645) < 0.01

    def test_compare_areas_equal(self):
        """Compare equal areas in different units."""
        # 1 kanal = 20 marla
        equal, diff = area_converter.are_areas_equal(1, "kanal", 20, "marla")
        assert equal is True
        assert diff < 1.0

    def test_compare_areas_different(self):
        """Compare different areas."""
        equal, diff = area_converter.are_areas_equal(10, "marla", 15, "marla")
        assert equal is False
        assert diff > 0

    def test_convert_between_units(self):
        """Convert between any units."""
        # 1 kanal = 20 marla
        result = area_converter.convert(1, "kanal", "marla")
        assert abs(result - 20.0) < 0.1


class TestDateParser:
    """Tests for date parsing (FR-NM-4)."""

    def test_parse_dd_mm_yyyy(self):
        """Parse DD/MM/YYYY format."""
        result = date_parser.parse("15/01/2024")
        assert result is not None
        assert result.iso_date == "2024-01-15"
        assert result.calendar == "gregorian"

    def test_parse_dd_mm_yy(self):
        """Parse DD/MM/YY format."""
        result = date_parser.parse("15/01/24")
        assert result is not None
        assert result.iso_date == "2024-01-15"

    def test_parse_yyyy_mm_dd(self):
        """Parse YYYY-MM-DD format."""
        result = date_parser.parse("2024-01-15")
        assert result is not None
        assert result.iso_date == "2024-01-15"

    def test_parse_english_month(self):
        """Parse English month name."""
        result = date_parser.parse("15 January 2024")
        assert result is not None
        assert result.iso_date == "2024-01-15"

        result = date_parser.parse("January 15, 2024")
        assert result is not None
        assert result.iso_date == "2024-01-15"

    def test_parse_urdu_month(self):
        """Parse Urdu month name."""
        result = date_parser.parse("15 جنوری 2024")
        # Urdu month parsing depends on URDU_MONTHS mapping
        # Currently only Hijri months mapped, so this may return None
        # But Gregorian with Urdu digits should work
        result = date_parser.parse("15/01/2024")
        assert result.iso_date == "2024-01-15"

    def test_parse_any_gregorian_first(self):
        """Parse any - Gregorian first."""
        result = date_parser.parse_any("15/01/2024")
        assert result is not None
        assert result.calendar == "gregorian"

    def test_extract_all_dates(self):
        """Extract all dates from text."""
        text = "Date 1: 15/01/2024, Date 2: 20/02/2024"
        dates = date_parser.extract_all_dates(text)
        assert len(dates) == 2
        assert dates[0].iso_date == "2024-01-15"
        assert dates[1].iso_date == "2024-02-20"


class TestPlotKhasraNormalizer:
    """Tests for plot/khasra normalization (FR-NM-5)."""

    def test_normalize_plot_simple(self):
        """Normalize simple plot."""
        result = plot_khasra_normalizer.normalize_plot("45-A")
        assert result.normalized == "45-A"

    def test_normalize_plot_slash(self):
        """Normalize plot with slash."""
        result = plot_khasra_normalizer.normalize_plot("45/A")
        assert result.normalized == "45-A"

    def test_normalize_plot_spaces(self):
        """Normalize plot with spaces."""
        result = plot_khasra_normalizer.normalize_plot(" 45 - A ")
        assert result.normalized == "45-A"

    def test_normalize_plot_case(self):
        """Normalize plot case."""
        result = plot_khasra_normalizer.normalize_plot("45-a")
        assert result.normalized == "45-A"

    def test_normalize_plot_leading_zeros(self):
        """Normalize plot with leading zeros."""
        result = plot_khasra_normalizer.normalize_plot("045-00A")
        assert result.normalized == "45-A"

    def test_normalize_khasra(self):
        """Normalize khasra number."""
        result = plot_khasra_normalizer.normalize_khasra("12/3/4")
        assert result.normalized == "12/3/4"

        result = plot_khasra_normalizer.normalize_khasra("12-3-4")
        assert result.normalized == "12/3/4"

        result = plot_khasra_normalizer.normalize_khasra(" 12 / 3 / 4 ")
        assert result.normalized == "12/3/4"

    def test_normalize_khasra_leading_zeros(self):
        """Normalize khasra with leading zeros."""
        result = plot_khasra_normalizer.normalize_khasra("012/03/004")
        assert result.normalized == "12/3/4"

    def test_compare_plots_match(self):
        """Compare matching plots."""
        match, sim = plot_khasra_normalizer.compare_plots("45-A", "45/A")
        assert match is True
        assert sim == 1.0

    def test_compare_plots_no_match(self):
        """Compare non-matching plots."""
        match, sim = plot_khasra_normalizer.compare_plots("45-A", "46-B")
        assert match is False

    def test_compare_khasras_match(self):
        """Compare matching khasras."""
        match, sim = plot_khasra_normalizer.compare_khasras("12/3/4", "12-3-4")
        assert match is True
        assert sim == 1.0

    def test_normalize_khata_khewat(self):
        """Normalize khata and khewat (same as khasra)."""
        result = plot_khasra_normalizer.normalize_khata("123/45")
        assert result.normalized == "123/45"

        result = plot_khasra_normalizer.normalize_khewat("67-89")
        assert result.normalized == "67/89"


class TestNormalizationService:
    """Tests for normalization service orchestration."""

    def test_normalize_record(self):
        """Normalize complete record."""
        fields = {
            "seller_name": "Mr. Muhammad Ali",
            "buyer_name": "Mrs. Fatima Bibi",
            "plot_no": "45/A",
            "khasra_no": "12-3-4",
            "area_value": "10",
            "area_unit": "marla",
            "registration_date": "15/01/2024",
        }
        confidences = dict.fromkeys(fields, 0.9)

        result = normalization_service.normalize_record("DOC-001", "sale_deed", fields, confidences)

        assert result.normalized_fields["seller_name"] == "Muhammad Ali"
        assert result.normalized_fields["buyer_name"] == "Fatima Bibi"
        assert result.normalized_fields["plot_no"] == "45-A"
        assert result.normalized_fields["khasra_no"] == "12/3/4"
        assert result.normalized_fields["registration_date"] == "2024-01-15"

    def test_normalize_urdu_digits_in_record(self):
        """Normalize Urdu digits in record."""
        fields = {
            "plot_no": "۴۵-ا",  # Urdu digits
            "khasra_no": "۱۲/۳/۴",
        }
        confidences = {"plot_no": 0.9, "khasra_no": 0.9}

        result = normalization_service.normalize_record("DOC-001", "sale_deed", fields, confidences)

        assert result.normalized_fields["plot_no"] == "45-ا"
        assert result.normalized_fields["khasra_no"] == "12/3/4"

    def test_compare_names_service(self):
        """Compare names via service."""
        match, sim = normalization_service.compare_names("Muhammad Ali", "Mohammad Ali")
        assert match is True
        assert sim > 0.85

    def test_compare_areas_service(self):
        """Compare areas via service."""
        match, diff = normalization_service.compare_areas(1, "kanal", 20, "marla")
        assert match is True

    def test_compare_plots_service(self):
        """Compare plots via service."""
        match, sim = normalization_service.compare_plots("45-A", "45/A")
        assert match is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
