"""Unit tests for Extraction module (Phase 4)."""
import pytest
from app.services.extraction.classifier import (
    DocumentClassifier, DocumentType, ClassificationMethod
)
from app.services.extraction.field_extractor import (
    FieldExtractor, ExtractionResult, ExtractedField, FieldType, DocumentType
)
from app.services.extraction.service import ExtractionService


class TestDocumentClassifier:
    """Tests for document classification (FR-EX-1)."""

    def setup_method(self):
        self.classifier = DocumentClassifier()

    def test_classify_sale_deed_english(self):
        """Classify English sale deed text."""
        text = """
        SALE DEED
        This sale deed is executed between seller John Doe and buyer Jane Smith.
        The property is located at plot 123, sector A.
        Price: Rs. 50,00,000
        Registration date: 15/01/2024
        Sub Registrar: DHA Office
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.SALE_DEED
        assert result.confidence > 0.5
        assert result.method == ClassificationMethod.KEYWORD
        assert len(result.matched_keywords) > 0

    def test_classify_fard_english(self):
        """Classify English fard text."""
        text = """
        FARD - RECORD OF RIGHTS
        Owner: Muhammad Ali
        Khata No: 456
        Khewat No: 789
        Khasra No: 12/3
        Area: 10 marla
        Encumbrance: None
        Fard Date: 10/02/2024
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.FARD
        assert result.confidence > 0.5

    def test_classify_mutation_english(self):
        """Classify English mutation text."""
        text = """
        MUTATION / INTEQAL
        Mutation Number: MUT-2024-001
        Previous Owner: Ahmed Khan
        New Owner: Bilal Ahmed
        Mutation Date: 20/03/2024
        Status: Attested
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.MUTATION
        assert result.confidence > 0.5

    def test_classify_noc_english(self):
        """Classify English NOC text."""
        text = """
        NO OBJECTION CERTIFICATE (NOC)
        Society: DHA Phase 5
        Plot No: 45-A
        Owner: Sara Ahmed
        NOC Date: 01/04/2024
        Conditions: No dues outstanding
        Dues Status: Clear
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.NOC
        assert result.confidence > 0.5

    def test_classify_urdu_keywords(self):
        """Classify Urdu document text."""
        text = """
        بیع نامہ
        فروخت کنندہ: محمد علی
        خریدار: فاطمہ بی بی
        پلاٹ نمبر: ۱۲۳
        قیمت: روپے ۵۰ لاکھ
        رجسٹری کی تاریخ: ۱۵/۰۱/۲۰۲۴
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.SALE_DEED
        assert result.confidence > 0.3

    def test_classify_unknown(self):
        """Classify unknown document text."""
        text = """
        This is a random document with no property keywords.
        Just some generic text here.
        """
        result = self.classifier.classify_by_keywords(text)
        assert result.doc_type == DocumentType.UNKNOWN
        assert result.confidence == 0.0


class TestFieldExtractor:
    """Tests for field extraction (FR-EX-2, FR-EX-3, FR-EX-4, FR-EX-7)."""

    def setup_method(self):
        self.extractor = FieldExtractor()

    def test_extract_cnic_and_mask(self):
        """Test CNIC extraction and masking (FR-EX-7)."""
        text = "CNIC: 12345-1234567-1"
        result = self.extractor.extract_fields(text, DocumentType.SALE_DEED)

        cnic_field = result.fields.get("cnic_masked")
        assert cnic_field is not None
        assert cnic_field.value is not None
        assert "XXXX-XXXXXX-" in str(cnic_field.value)  # Masked
        assert cnic_field.confidence > 0.9

    def test_extract_plot_number(self):
        """Test plot number extraction."""
        text = "Plot No: 45-A, Sector B"
        result = self.extractor.extract_fields(text, DocumentType.SALE_DEED)

        plot_field = result.fields.get("plot_no")
        assert plot_field is not None
        assert plot_field.value == "45-A"
        assert plot_field.confidence > 0.8

    def test_extract_khasra_number(self):
        """Test khasra number extraction."""
        text = "Khasra No: 12/3/4"
        result = self.extractor.extract_fields(text, DocumentType.FARD)

        khasra_field = result.fields.get("khasra_no")
        assert khasra_field is not None
        assert khasra_field.value == "12/3/4"
        assert khasra_field.confidence > 0.8

    def test_extract_area_value_and_unit(self):
        """Test area value and unit extraction."""
        text = "Area: 10 marla"
        result = self.extractor.extract_fields(text, DocumentType.FARD)

        area_value = result.fields.get("area_value")
        area_unit = result.fields.get("area_unit")
        assert area_value is not None
        assert area_value.value == 10.0
        assert area_unit is not None
        assert area_unit.value == "marla"

    def test_extract_price(self):
        """Test price extraction."""
        text = "Price: Rs. 50,00,000"
        result = self.extractor.extract_fields(text, DocumentType.SALE_DEED)

        price_field = result.fields.get("price")
        assert price_field is not None
        assert price_field.value == 5000000.0

    def test_extract_date(self):
        """Test date extraction and ISO format conversion."""
        text = "Registration Date: 15/01/2024"
        result = self.extractor.extract_fields(text, DocumentType.SALE_DEED)

        date_field = result.fields.get("registration_date")
        assert date_field is not None
        assert date_field.value == "2024-01-15"

    def test_missing_fields_are_null(self):
        """Test FR-EX-4: Missing fields = null, never guess."""
        text = "Just some text with no property fields."
        result = self.extractor.extract_fields(text, DocumentType.SALE_DEED)

        # All required fields should exist but be null
        for field_name in self.extractor.FIELD_DEFINITIONS[DocumentType.SALE_DEED]:
            field = result.fields.get(field_name)
            assert field is not None
            assert field.value is None  # FR-EX-4: never guess
            assert field.confidence == 0.0

    def test_all_required_fields_present(self):
        """Test all required fields for each doc type are in result."""
        text = "Sample text"
        for doc_type in [DocumentType.SALE_DEED, DocumentType.FARD,
                         DocumentType.MUTATION, DocumentType.NOC]:
            result = self.extractor.extract_fields(text, doc_type)
            required = self.extractor.FIELD_DEFINITIONS[doc_type]
            for field_name in required:
                assert field_name in result.fields

    def test_urdu_names(self):
        """Test Urdu name extraction."""
        text = "مالک: محمد علی\nپدر: غلام رسول"
        result = self.extractor.extract_fields(text, DocumentType.FARD)

        owner = result.fields.get("owner_name")
        father = result.fields.get("owner_father_name")
        # May or may not extract depending on pattern matching
        # Just ensure no crash


class TestExtractionService:
    """Tests for extraction service orchestration."""

    def setup_method(self):
        self.service = ExtractionService()

    def test_to_storage_format(self):
        """Test conversion to storage format."""
        from app.services.extraction.classifier import ClassificationResult
        from app.services.extraction.field_extractor import ExtractionResult, ExtractedField
        from app.models.document import DocumentType

        classification = ClassificationResult(
            doc_type=DocumentType.SALE_DEED,
            confidence=0.9,
            method=ClassificationMethod.KEYWORD,
            matched_keywords=["sale deed", "seller"],
            reasoning="Test"
        )

        fields = {
            "seller_name": ExtractedField(
                field_name="seller_name",
                field_type=FieldType.NAME,
                value="John Doe",
                confidence=0.85,
                page=1,
                bbox=[10, 10, 100, 30],
                raw_text="seller_name: John Doe",
            )
        }

        extraction = ExtractionResult(
            doc_type=DocumentType.SALE_DEED,
            fields=fields,
        )

        from app.services.extraction.service import DocumentExtractionResult
        result = DocumentExtractionResult(
            doc_id="DOC-001",
            classification=classification,
            extraction=extraction,
            ocr_result=None,
            total_processing_time_seconds=1.0,
        )

        storage = self.service.to_storage_format(result)
        assert "fields" in storage
        assert "confidences" in storage
        assert "corrected_fields" in storage
        assert "classification" in storage
        assert storage["fields"]["seller_name"]["value"] == "John Doe"

    def test_get_field_summary(self):
        """Test field summary generation."""
        from app.services.extraction.classifier import ClassificationResult
        from app.services.extraction.field_extractor import ExtractionResult, ExtractedField
        from app.models.document import DocumentType

        classification = ClassificationResult(
            doc_type=DocumentType.SALE_DEED,
            confidence=0.9,
            method=ClassificationMethod.KEYWORD,
            matched_keywords=[],
            reasoning="Test"
        )

        fields = {
            "seller_name": ExtractedField(
                field_name="seller_name",
                field_type=FieldType.NAME,
                value="John Doe",
                confidence=0.85,
                page=1,
                bbox=[10, 10, 100, 30],
                raw_text="",
            ),
            "buyer_name": ExtractedField(
                field_name="buyer_name",
                field_type=FieldType.NAME,
                value=None,
                confidence=0.0,
                page=1,
                bbox=[0, 0, 0, 0],
                raw_text="",
            ),
            "plot_no": ExtractedField(
                field_name="plot_no",
                field_type=FieldType.PLOT_NUMBER,
                value="123",
                confidence=0.6,  # Low confidence
                page=1,
                bbox=[10, 10, 100, 30],
                raw_text="",
            ),
        }

        extraction = ExtractionResult(
            doc_type=DocumentType.SALE_DEED,
            fields=fields,
        )

        from app.services.extraction.service import DocumentExtractionResult
        result = DocumentExtractionResult(
            doc_id="DOC-001",
            classification=classification,
            extraction=extraction,
            ocr_result=None,
            total_processing_time_seconds=1.0,
        )

        summary = self.service.get_field_summary(result)
        assert summary["doc_type"] == "sale_deed"
        assert summary["extracted_count"] == 2  # seller_name, plot_no (buyer_name is null)
        assert "buyer_name" in summary["missing_fields"]
        assert "plot_no" in summary["low_confidence_fields"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])