"""Field extractor - extracts structured fields from OCR text."""
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.core.logging import logger
from app.models.document import DocumentType


def extract_cnic_and_mask(cnic: str) -> str:
    """
    Extract and mask CNIC number for security.

    CNIC format: XXXXX-XXXXXXX-X (13 digits with hyphens)
    Masked format: XXXXX-XXXXXX-X (middle 7 digits masked)
    """
    if not cnic:
        return cnic

    # CNIC pattern: 5 digits - 7 digits - 1 digit
    pattern = r'^(\d{5})-(\d{7})-(\d)$'
    match = re.match(pattern, cnic.strip())

    if match:
        return f"{match.group(1)}-XXXXXX-{match.group(3)}"

    # If format doesn't match, return as-is (could log warning)
    return cnic


class FieldType(str, Enum):
    """Types of fields for extraction."""
    NAME = "name"
    FATHER_NAME = "father_name"
    CNIC = "cnic"
    PLOT_NUMBER = "plot_number"
    KHASRA_NUMBER = "khasra_number"
    KHATA_NUMBER = "khata_number"
    KHEWAT_NUMBER = "khewat_number"
    AREA_VALUE = "area_value"
    AREA_UNIT = "area_unit"
    PRICE = "price"
    DATE = "date"
    REGISTRATION_DATE = "registration_date"
    FARD_DATE = "fard_date"
    MUTATION_DATE = "mutation_date"
    NOC_DATE = "noc_date"
    SUB_REGISTRAR = "sub_registrar"
    SOCIETY_NAME = "society_name"
    ENCUMBRANCE = "encumbrance"
    MUTATION_NUMBER = "mutation_number"
    MUTATION_STATUS = "mutation_status"
    CONDITIONS = "conditions"
    DUES_STATUS = "dues_status"
    PREVIOUS_OWNER = "previous_owner"
    NEW_OWNER = "new_owner"
    UNKNOWN = "unknown"


@dataclass
class ExtractedField:
    """A single extracted field with metadata."""
    field_name: str
    field_type: FieldType
    value: Any
    confidence: float
    page: int
    bbox: list[float]  # [x1, y1, x2, y2]
    raw_text: str


@dataclass
class ExtractionResult:
    """Complete extraction result for a document."""
    doc_type: DocumentType
    fields: dict[str, ExtractedField] = field(default_factory=dict)
    raw_text: str = ""
    processing_time_seconds: float = 0.0


class FieldExtractor:
    """
    Extract structured fields from OCR text based on document type.

    FR-EX-2: The system shall extract the fields defined in section 7
    into a schema-validated JSON record.
    FR-EX-3: The system shall attach a confidence score (0 to 1)
    to every extracted field.
    FR-EX-4: The system shall mark missing fields as null, never guess a value.
    """

    # Field definitions per document type (from SRS 7.2)
    FIELD_DEFINITIONS = {
        DocumentType.SALE_DEED: [
            "seller_name", "seller_father_name", "buyer_name", "buyer_father_name",
            "cnic_masked", "plot_no", "khasra_no", "area_value", "area_unit",
            "price", "registration_date", "sub_registrar"
        ],
        DocumentType.FARD: [
            "owner_name", "owner_father_name", "khata_no", "khewat_no",
            "khasra_no", "area_value", "area_unit", "encumbrance_text", "fard_date"
        ],
        DocumentType.MUTATION: [
            "mutation_no", "previous_owner", "new_owner", "mutation_date", "status"
        ],
        DocumentType.NOC: [
            "society_name", "plot_no", "owner_name", "noc_date", "conditions", "dues_status"
        ],
    }

    # Regex patterns for field extraction
    PATTERNS = {
        FieldType.CNIC: [
            re.compile(r'\b\d{5}-\d{7}-\d\b'),  # 12345-1234567-1
            re.compile(r'\b\d{13}\b'),            # 1234512345671
        ],
        FieldType.PLOT_NUMBER: [
            re.compile(r'\b(?:plot|پلاٹ)\s+(?:no|نمبر|#)\.?\s*[:#/-]?\s*([A-Za-z0-9/-]+)', re.IGNORECASE),
            re.compile(r'\b(?:plot|پلاٹ)\s*[#:/-]\s*([A-Za-z0-9/-]+)', re.IGNORECASE),
            re.compile(r'\b(?:plot|پلاٹ)\s*[#:/-]?\s*([A-Za-z0-9/-]+)', re.IGNORECASE),
        ],
        FieldType.KHASRA_NUMBER: [
            re.compile(r'\b(?:khasra|کھسرہ)\s+(?:no|نمبر|#)\.?\s*[:#/-]?\s*([0-9/-]+)', re.IGNORECASE),
            re.compile(r'\b(?:khasra|کھسرہ)\s*[#:/-]\s*([0-9/-]+)', re.IGNORECASE),
            re.compile(r'\b(?:khasra|کھسرہ)\s*[#:/-]?\s*([0-9/-]+)', re.IGNORECASE),
        ],
        FieldType.KHATA_NUMBER: [
            re.compile(r'\b(?:khata|کھتہ)\s*[#:/-]?\s*([0-9/-]+)', re.IGNORECASE),
        ],
        FieldType.KHEWAT_NUMBER: [
            re.compile(r'\b(?:khewat|کھیوٹ)\s*[#:/-]?\s*([0-9/-]+)', re.IGNORECASE),
        ],
        FieldType.AREA_VALUE: [
            re.compile(r'\b(?:area|raqba|رقبہ)\s*[#:/-]?\s*([0-9.,]+)', re.IGNORECASE),
            re.compile(r'\b([0-9.,]+)\s*(?:marla|kanal|sq\.?\s*ft|sq\.?\s*yd)', re.IGNORECASE),
        ],
        FieldType.AREA_UNIT: [
            re.compile(r'\b(marla|kanal|sq\.?\s*ft|sq\.?\s*yd|square\s+feet|square\s+yards)\b', re.IGNORECASE),
        ],
        FieldType.PRICE: [
            re.compile(r'\b(?:price|consideration|قیمت|ملیت)\s*[#:/-]?\s*(?:Rs\.?|PKR)?\s*([0-9.,]+)', re.IGNORECASE),
            re.compile(r'\b(?:Rs\.?|PKR)\s*([0-9.,]+)', re.IGNORECASE),
        ],
        FieldType.DATE: [
            re.compile(r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b'),  # DD/MM/YYYY
            re.compile(r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b'),    # YYYY/MM/DD
        ],
    }

    # Urdu month names for date parsing
    URDU_MONTHS = {
        'محرم': 1, 'صفر': 2, 'ربیع الاول': 3, 'ربیع الثانی': 4,
        'جمادی الاول': 5, 'جمادی الثانی': 6, 'رجب': 7, 'شعبان': 8,
        'رمضان': 9, 'شوال': 10, 'ذوالقعدہ': 11, 'ذوالحجہ': 12,
    }

    def __init__(self):
        self._field_extractors = self._build_extractors()

    def _build_extractors(self) -> dict[DocumentType, dict[str, callable]]:
        """Build field extraction functions for each document type."""
        return {
            DocumentType.SALE_DEED: {
                "seller_name": self._extract_name("seller"),
                "seller_father_name": self._extract_father_name("seller"),
                "buyer_name": self._extract_name("buyer"),
                "buyer_father_name": self._extract_father_name("buyer"),
                "cnic_masked": self._extract_cnic,
                "plot_no": self._extract_plot_no,
                "khasra_no": self._extract_khasra_no,
                "area_value": self._extract_area_value,
                "area_unit": self._extract_area_unit,
                "price": self._extract_price,
                "registration_date": self._extract_registration_date,
                "sub_registrar": self._extract_sub_registrar,
            },
            DocumentType.FARD: {
                "owner_name": self._extract_name("owner"),
                "owner_father_name": self._extract_father_name("owner"),
                "khata_no": self._extract_khata_no,
                "khewat_no": self._extract_khewat_no,
                "khasra_no": self._extract_khasra_no,
                "area_value": self._extract_area_value,
                "area_unit": self._extract_area_unit,
                "encumbrance_text": self._extract_encumbrance,
                "fard_date": self._extract_fard_date,
            },
            DocumentType.MUTATION: {
                "mutation_no": self._extract_mutation_no,
                "previous_owner": self._extract_name("previous_owner"),
                "new_owner": self._extract_name("new_owner"),
                "mutation_date": self._extract_mutation_date,
                "status": self._extract_mutation_status,
            },
            DocumentType.NOC: {
                "society_name": self._extract_society_name,
                "plot_no": self._extract_plot_no,
                "owner_name": self._extract_name("owner"),
                "noc_date": self._extract_noc_date,
                "conditions": self._extract_conditions,
                "dues_status": self._extract_dues_status,
            },
        }

    def extract_fields(
        self,
        ocr_text: str,
        doc_type: DocumentType,
        page_number: int = 1,
        bounding_boxes: list[dict] = None,
    ) -> ExtractionResult:
        """
        Extract all fields for a document type.

        FR-EX-2: Extract fields into schema-validated JSON
        FR-EX-3: Attach confidence score to every field
        FR-EX-4: Mark missing fields as null, never guess
        """
        import time
        start_time = time.time()

        # Get field definitions for this document type
        required_fields = self.FIELD_DEFINITIONS.get(doc_type, [])
        extractors = self._field_extractors.get(doc_type, {})

        fields = {}
        for field_name in required_fields:
            extractor = extractors.get(field_name)
            if extractor:
                result = extractor(ocr_text, page_number, bounding_boxes)
                if result:
                    fields[field_name] = result
                else:
                    # FR-EX-4: Missing fields = null (don't guess)
                    fields[field_name] = ExtractedField(
                        field_name=field_name,
                        field_type=FieldType.UNKNOWN,
                        value=None,
                        confidence=0.0,
                        page=page_number,
                        bbox=[0, 0, 0, 0],
                        raw_text="",
                    )
            else:
                # No extractor defined - mark as null
                fields[field_name] = ExtractedField(
                    field_name=field_name,
                    field_type=FieldType.UNKNOWN,
                    value=None,
                    confidence=0.0,
                    page=page_number,
                    bbox=[0, 0, 0, 0],
                    raw_text="",
                )

        processing_time = time.time() - start_time
        logger.info(f"Extracted {len(fields)} fields for {doc_type.value} in {processing_time:.3f}s")

        return ExtractionResult(
            doc_type=doc_type,
            fields=fields,
            raw_text=ocr_text,
            processing_time_seconds=processing_time,
        )

    def _find_bbox_for_text(self, text: str, bounding_boxes: list[dict]) -> list[float]:
        """Find bounding box for extracted text."""
        if not bounding_boxes:
            return [0, 0, 0, 0]

        for box in bounding_boxes:
            if text.lower() in box.get("text", "").lower():
                return box.get("bbox", [0, 0, 0, 0])
        return [0, 0, 0, 0]

    # --- Field-specific extractors ---

    def _extract_name(self, role: str):
        """Extract name (seller/buyer/owner/etc)."""
        patterns = [
            re.compile(rf'\b(?:{role}|{self._urdu_role(role)})\s*[#:/-]?\s*([A-Za-z\s\.]+)', re.IGNORECASE),
            re.compile(r'\b(?:name|نام)\s+([A-Za-z\s\.]+)', re.IGNORECASE),
        ]

        def extractor(text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
            for pattern in patterns:
                match = pattern.search(text)
                if match:
                    name = match.group(1).strip()
                    # Clean up name
                    name = re.sub(r'\s+', ' ', name).strip()
                    if len(name) > 2:
                        bbox = self._find_bbox_for_text(name, boxes)
                        return ExtractedField(
                            field_name=f"{role}_name",
                            field_type=FieldType.NAME,
                            value=name,
                            confidence=0.8,
                            page=page,
                            bbox=bbox,
                            raw_text=match.group(0),
                        )
            return None
        return extractor

    def _urdu_role(self, role: str) -> str:
        """Get Urdu equivalent of role."""
        roles = {
            "seller": "بائع|فروخت کننده",
            "buyer": "خریدار|مشتری",
            "owner": "مالک",
            "previous_owner": "پچھلا مالک",
            "new_owner": "نیا مالک",
        }
        return roles.get(role, role)

    def _extract_father_name(self, role: str):
        """Extract father's name."""
        patterns = [
            re.compile(r'\b(?:father|walid|پدر|والد)\s*(?:name|نام)?\s*[#:/-]?\s*([A-Za-z\s\.]+)', re.IGNORECASE),
            re.compile(r'\b(?:s/o|d/o|بن|بیٹی)\s+([A-Za-z\s\.]+)', re.IGNORECASE),
        ]

        def extractor(text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
            for pattern in patterns:
                match = pattern.search(text)
                if match:
                    name = match.group(1).strip()
                    name = re.sub(r'\s+', ' ', name).strip()
                    if len(name) > 2:
                        bbox = self._find_bbox_for_text(name, boxes)
                        return ExtractedField(
                            field_name=f"{role}_father_name",
                            field_type=FieldType.FATHER_NAME,
                            value=name,
                            confidence=0.75,
                            page=page,
                            bbox=bbox,
                            raw_text=match.group(0),
                        )
            return None
        return extractor

    def _extract_cnic(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        """Extract and mask CNIC."""
        for pattern in self.PATTERNS[FieldType.CNIC]:
            match = pattern.search(text)
            if match:
                cnic = match.group(0)
                # Mask: show only last 4 digits
                masked = self._mask_cnic(cnic)
                bbox = self._find_bbox_for_text(cnic, boxes)
                return ExtractedField(
                    field_name="cnic_masked",
                    field_type=FieldType.CNIC,
                    value=masked,
                    confidence=0.95,
                    page=page,
                    bbox=bbox,
                    raw_text=cnic,
                )
        return None

    def _mask_cnic(self, cnic: str) -> str:
        """Mask CNIC - show only last 4 digits (FR-EX-7)."""
        digits = re.sub(r'\D', '', cnic)
        if len(digits) >= 4:
            return f"XXXX-XXXXXX-{digits[-4:]}"
        return "XXXX-XXXXXX-XXXX"

    def _extract_plot_no(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.PLOT_NUMBER]:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="plot_no",
                    field_type=FieldType.PLOT_NUMBER,
                    value=value,
                    confidence=0.85,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_khasra_no(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.KHASRA_NUMBER]:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="khasra_no",
                    field_type=FieldType.KHASRA_NUMBER,
                    value=value,
                    confidence=0.85,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_khata_no(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.KHATA_NUMBER]:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="khata_no",
                    field_type=FieldType.KHATA_NUMBER,
                    value=value,
                    confidence=0.85,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_khewat_no(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.KHEWAT_NUMBER]:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="khewat_no",
                    field_type=FieldType.KHEWAT_NUMBER,
                    value=value,
                    confidence=0.85,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_area_value(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.AREA_VALUE]:
            match = pattern.search(text)
            if match:
                value_str = match.group(1).replace(',', '')
                try:
                    value = float(value_str)
                    bbox = self._find_bbox_for_text(value_str, boxes)
                    return ExtractedField(
                        field_name="area_value",
                        field_type=FieldType.AREA_VALUE,
                        value=value,
                        confidence=0.8,
                        page=page,
                        bbox=bbox,
                        raw_text=match.group(0),
                    )
                except ValueError:
                    pass
        return None

    def _extract_area_unit(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.AREA_UNIT]:
            match = pattern.search(text)
            if match:
                value = match.group(1).lower().strip()
                # Normalize
                if 'marla' in value:
                    value = 'marla'
                elif 'kanal' in value:
                    value = 'kanal'
                elif 'ft' in value or 'feet' in value:
                    value = 'sqft'
                elif 'yd' in value or 'yard' in value:
                    value = 'sqyd'
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="area_unit",
                    field_type=FieldType.AREA_UNIT,
                    value=value,
                    confidence=0.8,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_price(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.PRICE]:
            match = pattern.search(text)
            if match:
                value_str = match.group(1).replace(',', '')
                try:
                    value = float(value_str)
                    bbox = self._find_bbox_for_text(value_str, boxes)
                    return ExtractedField(
                        field_name="price",
                        field_type=FieldType.PRICE,
                        value=value,
                        confidence=0.75,
                        page=page,
                        bbox=bbox,
                        raw_text=match.group(0),
                    )
                except ValueError:
                    pass
        return None

    def _extract_registration_date(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        for pattern in self.PATTERNS[FieldType.DATE]:
            match = pattern.search(text)
            if match:
                value = self._parse_date(match.group(0))
                if value:
                    bbox = self._find_bbox_for_text(match.group(0), boxes)
                    return ExtractedField(
                        field_name="registration_date",
                        field_type=FieldType.REGISTRATION_DATE,
                        value=value,
                        confidence=0.8,
                        page=page,
                        bbox=bbox,
                        raw_text=match.group(0),
                    )
        return None

    def _extract_fard_date(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        return self._extract_registration_date(text, page, boxes)

    def _extract_mutation_date(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        return self._extract_registration_date(text, page, boxes)

    def _extract_noc_date(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        return self._extract_registration_date(text, page, boxes)

    def _parse_date(self, date_str: str) -> str | None:
        """Parse date string to ISO 8601 format."""
        # Try various formats
        patterns = [
            (r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', '%d-%m-%Y'),  # DD-MM-YYYY
            (r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})', '%Y-%m-%d'),  # YYYY-MM-DD
        ]
        for pattern, fmt in patterns:
            match = re.match(pattern, date_str)
            if match:
                try:
                    from datetime import datetime
                    if fmt == '%d-%m-%Y':
                        day, month, year = match.groups()
                    else:
                        year, month, day = match.groups()
                    return datetime(int(year), int(month), int(day)).date().isoformat()
                except ValueError:
                    pass
        return None

    def _extract_sub_registrar(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:sub.?registrar|سب.?رجسٹرار)\s*[#:/-]?\s*([A-Za-z\s]+)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="sub_registrar",
                    field_type=FieldType.SUB_REGISTRAR,
                    value=value,
                    confidence=0.7,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_society_name(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:society|سوسائٹی)\s*[#:/-]?\s*([A-Za-z\s]+)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="society_name",
                    field_type=FieldType.SOCIETY_NAME,
                    value=value,
                    confidence=0.8,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_encumbrance(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:encumbrance|mortgage|قرض|گروی|charge)\s*[#:/-]?\s*(.+?)(?:\n|\.)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="encumbrance_text",
                    field_type=FieldType.ENCUMBRANCE,
                    value=value,
                    confidence=0.7,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_mutation_no(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:mutation|انتقال)\s*(?:no|نمبر|#)\.?\s*([0-9/-]+)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="mutation_no",
                    field_type=FieldType.MUTATION_NUMBER,
                    value=value,
                    confidence=0.85,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_mutation_status(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:status|حالت)\s*[#:/-]?\s*(\w+)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="status",
                    field_type=FieldType.MUTATION_STATUS,
                    value=value,
                    confidence=0.8,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_conditions(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:conditions|شرائط)\s*[#:/-]?\s*(.+?)(?:\n|\.)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="conditions",
                    field_type=FieldType.CONDITIONS,
                    value=value,
                    confidence=0.7,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None

    def _extract_dues_status(self, text: str, page: int, boxes: list[dict]) -> ExtractedField | None:
        patterns = [
            re.compile(r'\b(?:dues|بکایہ|arrears)\s*[#:/-]?\s*(\w+)', re.IGNORECASE),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                bbox = self._find_bbox_for_text(value, boxes)
                return ExtractedField(
                    field_name="dues_status",
                    field_type=FieldType.DUES_STATUS,
                    value=value,
                    confidence=0.75,
                    page=page,
                    bbox=bbox,
                    raw_text=match.group(0),
                )
        return None


# Global extractor instance
field_extractor = FieldExtractor()
