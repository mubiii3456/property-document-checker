"""Report generation service - Phase 7: Report Generation.

FR-RP-1: Report structure (case summary, extracted fields, flags, passed checks)
FR-RP-2: Side-by-side evidence for conflicts
FR-RP-3: Export formats (PDF + JSON)
FR-RP-4: Legal disclaimer on every page
FR-RP-5: Safe wording only ("Check these items" — never "safe"/"clear title")
FR-RP-6: Urdu report output (localization)
"""
import json
import uuid
from datetime import datetime
from io import BytesIO
from typing import Any

from fpdf import FPDF

from app.config.settings import settings
from app.core.logging import logger
from app.db.session import get_db
from app.models.case import Case, CaseStatus
from app.models.document import Document, DocumentType, DocumentStatus
from app.models.extracted_record import ExtractedRecord
from app.models.flag import Flag, FlagSeverity, FlagStatus
from app.models.rule_result import RuleResult, RuleResultStatus
from app.services.matching.service import matching_service
from app.services.reports.models import (
    ReportData,
    ReportFormat,
    ReportStatus,
    CaseSummary,
    DocumentSummary,
    ExtractedFieldSummary,
    FlagSummary,
    RuleResultSummary,
    SideBySideComparison,
)


class ReportGenerator:
    """Generates reports in PDF and JSON formats."""

    # Safe wording replacements (FR-RP-5)
    UNSAFE_PHRASES = {
        "clear title": "title review needed",
        "safe": "review recommended",
        "no risk": "no issues detected",
        "risk-free": "no flags raised",
        "clean": "no discrepancies found",
        "verified": "checked",
        "confirmed": "matches found",
        "certified": "reviewed",
        "guaranteed": "no automatic guarantee",
        "secure": "review advised",
    }

    def __init__(self):
        self.safe_wording_enabled = True

    def _apply_safe_wording(self, text: str) -> str:
        """Replace unsafe phrases with safe alternatives (FR-RP-5)."""
        if not self.safe_wording_enabled:
            return text

        result = text
        for unsafe, safe in self.UNSAFE_PHRASES.items():
            # Case-insensitive replacement
            import re
            result = re.sub(re.escape(unsafe), safe, result, flags=re.IGNORECASE)
        return result

    def _sanitize_for_pdf(self, text: str, has_unicode_font: bool = False) -> str:
        """Sanitize text for PDF output (replace non-Latin-1 chars)."""
        if has_unicode_font:
            return text
        # Replace common problematic characters
        replacements = {
            '—': '--',   # em dash
            '–': '-',    # en dash
            '‘': "'",    # left single quote
            '’': "'",    # right single quote
            '“': '"',    # left double quote
            '”': '"',    # right double quote
            '…': '...',  # ellipsis
            '•': '*',    # bullet
            ' ': ' ',    # non-breaking space
            '€': 'EUR',  # euro
            '£': 'GBP',  # pound
            '©': '(c)',  # copyright
            '®': '(R)',  # registered
            '™': '(TM)', # trademark
        }
        result = text
        for old, new in replacements.items():
            result = result.replace(old, new)
        # Remove any remaining non-Latin-1 chars
        try:
            result.encode('latin-1')
            return result
        except UnicodeEncodeError:
            return ''.join(c if ord(c) < 256 else '?' for c in result)

    async def generate_report_data(self, case_id: str, db) -> ReportData:
        """Build complete report data structure (FR-RP-1)."""
        # Get case
        case_result = await db.execute(
            Case.__table__.select().where(Case.case_id == case_id)
        )
        case = case_result.scalar_one_or_none()
        if not case:
            raise ValueError(f"Case not found: {case_id}")

        # Get documents
        doc_result = await db.execute(
            Document.__table__.select().where(Document.case_id == case_id)
        )
        documents = doc_result.scalars().all()

        # Get flags
        flags = await matching_service.get_flags(case_id, db)

        # Get rule results
        rule_results = await matching_service.get_rule_results(case_id, db)

        # Get extracted records
        extracted_records = {}
        for doc in documents:
            rec_result = await db.execute(
                ExtractedRecord.__table__.select().where(ExtractedRecord.doc_id == doc.doc_id)
            )
            extracted = rec_result.scalar_one_or_none()
            if extracted:
                extracted_records[doc.doc_id] = extracted

        # Build case summary
        severity_counts = {"high": 0, "medium": 0, "low": 0}
        for flag in flags:
            severity_counts[flag.severity.value] += 1

        result_counts = {"pass": 0, "fail": 0, "not_checked": 0, "error": 0}
        for rr in rule_results:
            result_counts[rr.result.value] += 1

        case_summary = CaseSummary(
            case_id=case.case_id,
            society=case.society,
            status=case.status.value,
            created_at=case.created_at,
            total_documents=len(documents),
            total_flags=len(flags),
            flags_by_severity=severity_counts,
            total_rules=len(rule_results),
            rules_by_result=result_counts,
        )

        # Build document summaries
        doc_summaries = []
        for doc in documents:
            extracted = extracted_records.get(doc.doc_id)
            fields_count = len(extracted.fields) if extracted else 0
            avg_conf = sum(extracted.confidences.values()) / len(extracted.confidences) if extracted and extracted.confidences else 0.0

            doc_summaries.append(DocumentSummary(
                doc_id=doc.doc_id,
                doc_type=doc.doc_type.value,
                filename=doc.filename,
                upload_date=doc.uploaded_at,
                ocr_status=doc.status.value,
                extraction_status=doc.status.value,
                fields_extracted=fields_count,
                avg_confidence=round(avg_conf, 2),
            ))

        # Build extracted field summaries with conflict detection
        field_summaries = await self._build_field_summaries(documents, extracted_records)

        # Build flag summaries
        flag_summaries = [
            FlagSummary(
                flag_id=f.flag_id,
                rule_id=f.rule_id,
                severity=f.severity.value,
                title=self._apply_safe_wording(f.title),
                description=self._apply_safe_wording(f.description),
                evidence=f.evidence,
                confidence=f.confidence,
                suggested_next_step=self._apply_safe_wording(f.suggested_next_step) if f.suggested_next_step else None,
                status=f.status.value,
            )
            for f in flags
        ]

        # Build rule result summaries
        rule_summaries = [
            RuleResultSummary(
                rule_id=r.rule_id,
                result=r.result.value,
                details=self._apply_safe_wording(r.details) if r.details else None,
                fields_compared=eval(r.fields_compared) if r.fields_compared else None,
            )
            for r in rule_results
        ]

        return ReportData(
            case_summary=case_summary,
            documents=doc_summaries,
            extracted_fields=field_summaries,
            flags=flag_summaries,
            rule_results=rule_summaries,
        )

    async def _build_field_summaries(self, documents: list, extracted_records: dict) -> list[ExtractedFieldSummary]:
        """Build field summaries with conflict detection."""
        # Collect all unique field names across all documents
        all_fields = set()
        for extracted in extracted_records.values():
            all_fields.update(extracted.fields.keys())

        field_summaries = []
        for field_name in sorted(all_fields):
            values = {}
            confidences = {}
            normalized_values = {}

            for doc in documents:
                extracted = extracted_records.get(doc.doc_id)
                if extracted and field_name in extracted.fields:
                    values[doc.doc_id] = extracted.fields[field_name].get("value")
                    confidences[doc.doc_id] = extracted.confidences.get(field_name, 0.0)
                    # Normalized value would come from normalization service
                    normalized_values[doc.doc_id] = extracted.fields[field_name].get("value")

            # Detect conflicts
            unique_values = set(str(v).strip().lower() for v in values.values() if v is not None)
            has_conflict = len(unique_values) > 1
            conflict_details = None

            if has_conflict:
                conflict_details = f"Conflicting values across documents: {', '.join(f'{k}={v}' for k, v in values.items())}"

            field_summaries.append(ExtractedFieldSummary(
                field_name=field_name,
                values=values,
                confidences=confidences,
                normalized_values=normalized_values,
                has_conflict=has_conflict,
                conflict_details=self._apply_safe_wording(conflict_details) if conflict_details else None,
            ))

        return field_summaries

    def generate_json(self, report_data: ReportData) -> bytes:
        """Export report as JSON (FR-RP-3)."""
        # Convert dataclass to dict
        def to_dict(obj):
            if hasattr(obj, '__dataclass_fields__'):
                result = {}
                for field_name, field_def in obj.__dataclass_fields__.items():
                    value = getattr(obj, field_name)
                    if hasattr(value, '__dataclass_fields__'):
                        result[field_name] = to_dict(value)
                    elif isinstance(value, list):
                        result[field_name] = [to_dict(v) if hasattr(v, '__dataclass_fields__') else v for v in value]
                    elif isinstance(value, dict):
                        result[field_name] = {k: to_dict(v) if hasattr(v, '__dataclass_fields__') else v for k, v in value.items()}
                    elif isinstance(value, datetime):
                        result[field_name] = value.isoformat()
                    elif isinstance(value, (str, int, float, bool, type(None))):
                        result[field_name] = value
                    else:
                        result[field_name] = str(value)
                return result
            return str(obj)

        return json.dumps(to_dict(report_data), indent=2, ensure_ascii=False).encode('utf-8')

    def generate_pdf(self, report_data: ReportData, language: str = "en") -> bytes:
        """Generate PDF report (FR-RP-3, FR-RP-4, FR-RP-5, FR-RP-6)."""
        pdf = ReportPDF(report_data, language, self)
        output = pdf.output(dest='S')
        if isinstance(output, bytearray):
            return bytes(output)
        return output.encode('latin-1')


class ReportPDF(FPDF):
    """Custom PDF generator for property document reports."""

    def __init__(self, report_data: ReportData, language: str = "en", generator: ReportGenerator = None):
        super().__init__()
        self.report_data = report_data
        self.language = language  # "en" or "ur"
        self.generator = generator or ReportGenerator()
        self.set_auto_page_break(auto=True, margin=25)

        # Try to add Unicode fonts, fall back to built-in
        self._setup_fonts()

    def _setup_fonts(self):
        """Setup fonts with fallback to built-in."""
        import os

        # Try to find DejaVu fonts (common locations)
        font_paths = [
            # Linux
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            # Windows (if installed)
            'C:/Windows/Fonts/DejaVuSans.ttf',
            'C:/Windows/Fonts/DejaVuSans-Bold.ttf',
            # macOS
            '/Library/Fonts/DejaVuSans.ttf',
            '/Library/Fonts/DejaVuSans-Bold.ttf',
        ]

        self.has_unicode_font = False
        for path in font_paths:
            if os.path.exists(path):
                try:
                    if 'Bold' in path:
                        self.add_font('DejaVu', 'B', path, uni=True)
                    else:
                        self.add_font('DejaVu', '', path, uni=True)
                    self.has_unicode_font = True
                except Exception:
                    pass

        # Try to find Urdu font
        urdu_font_paths = [
            '/usr/share/fonts/truetype/noto/NotoNastaliqUrdu-Regular.ttf',
            'C:/Windows/Fonts/NotoNastaliqUrdu-Regular.ttf',
            '/Library/Fonts/NotoNastaliqUrdu-Regular.ttf',
        ]
        for path in urdu_font_paths:
            if os.path.exists(path):
                try:
                    self.add_font('NotoNastaliq', '', path, uni=True)
                    self.has_urdu_font = True
                    break
                except Exception:
                    pass
        else:
            self.has_urdu_font = False

        if not self.has_unicode_font:
            # Use built-in helvetica (Latin-1 only)
            self.set_font('helvetica', '', 10)

    def _set_font(self, style: str = '', size: int = 10):
        """Set font with fallback."""
        if self.has_unicode_font:
            self.set_font('DejaVu', style, size)
        else:
            # Map styles to helvetica
            style_map = {'': '', 'B': 'B', 'I': 'I', 'BI': 'BI'}
            self.set_font('helvetica', style_map.get(style, ''), size)

    def header(self):
        """Page header with case info."""
        if self.page_no() == 1:
            return  # Cover page handled separately

        self._set_font('B', 8)
        self.set_text_color(100, 100, 100)
        case_id = self.report_data.case_summary.case_id
        self.cell(0, 5, f'Property Document Checker Report - Case: {case_id}', align='C')
        self.ln(8)

    def footer(self):
        """Page footer with legal disclaimer (FR-RP-4)."""
        self.set_y(-30)
        self._set_font('I', 6)
        self.set_text_color(128, 128, 128)

        disclaimer = self.report_data.disclaimer_urdu if self.language == "ur" else self.report_data.disclaimer
        if self.generator:
            disclaimer = self.generator._sanitize_for_pdf(disclaimer, self.has_unicode_font)
        self.multi_cell(0, 3, disclaimer, align='C')

        self.ln(3)
        self._set_font('', 7)
        self.cell(0, 4, f'Page {self.page_no()}/{{nb}}', align='C')

    def add_cover_page(self):
        """Add report cover page."""
        self.add_page()
        self.ln(40)

        # Title
        self._set_font('B', 24)
        self.set_text_color(0, 51, 102)
        title = "جائیداد دستاویز چیکر رپورٹ" if self.language == "ur" else "Property Document Checker Report"
        title = self._sanitize_for_pdf(title)
        self.cell(0, 12, title, align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(10)

        # Case ID
        self._set_font('', 16)
        self.set_text_color(0, 0, 0)
        case_id = self._sanitize_for_pdf(self.report_data.case_summary.case_id)
        self.cell(0, 10, f"Case ID: {case_id}", align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(5)

        # Society
        if self.report_data.case_summary.society:
            self._set_font('', 12)
            self.set_text_color(80, 80, 80)
            label = "سائٹی: " if self.language == "ur" else "Society: "
            label = self._sanitize_for_pdf(label)
            society = self._sanitize_for_pdf(self.report_data.case_summary.society)
            self.cell(0, 8, f"{label}{society}", align='C', new_x="LMARGIN", new_y="NEXT")
            self.ln(15)

        # Generated info
        self._set_font('', 10)
        self.set_text_color(100, 100, 100)
        gen_label = "تخلیق شدہ: " if self.language == "ur" else "Generated: "
        gen_label = self._sanitize_for_pdf(gen_label)
        self.cell(0, 6, f"{gen_label}{self.report_data.generated_at.strftime('%Y-%m-%d %H:%M UTC')}", align='C', new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 6, f"Version: {self.report_data.version}", align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(20)

        # Summary box
        self.set_fill_color(240, 245, 250)
        self.set_draw_color(0, 51, 102)
        self.rect(20, self.get_y(), 170, 50, style='DF')
        self.set_xy(25, self.get_y() + 5)

        self._set_font('B', 11)
        self.set_text_color(0, 51, 102)
        summary_label = "خلاصہ" if self.language == "ur" else "Summary"
        self.cell(0, 7, summary_label, new_x="LMARGIN", new_y="NEXT")
        self.set_x(25)

        self._set_font('', 10)
        self.set_text_color(0, 0, 0)
        flags = self.report_data.case_summary.total_flags
        high = self.report_data.case_summary.flags_by_severity.get('high', 0)
        med = self.report_data.case_summary.flags_by_severity.get('medium', 0)
        low = self.report_data.case_summary.flags_by_severity.get('low', 0)

        items = [
            (f"Total Documents: {self.report_data.case_summary.total_documents}", f"کुल دستاویزات: {self.report_data.case_summary.total_documents}"),
            (f"Total Flags: {flags} (High: {high}, Medium: {med}, Low: {low})", f"کुल فلیگز: {flags} (اعلی: {high}, درمیانہ: {med}, کم: {low})"),
            (f"Rules Checked: {self.report_data.case_summary.total_rules}", f"چیک کیے گئے قواعد: {self.report_data.case_summary.total_rules}"),
            (f"Passed: {self.report_data.case_summary.rules_by_result.get('pass', 0)}, Failed: {self.report_data.case_summary.rules_by_result.get('fail', 0)}", f"کامیاب: {self.report_data.case_summary.rules_by_result.get('pass', 0)}, ناکام: {self.report_data.case_summary.rules_by_result.get('fail', 0)}"),
        ]

        for en_text, ur_text in items:
            text = ur_text if self.language == "ur" else en_text
            self.cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
            self.set_x(25)

    def add_case_summary(self):
        """Add case summary section."""
        self.add_page()
        self._section_title("Case Summary", "کیس کا خلاصہ")

        cs = self.report_data.case_summary
        data = [
            ("Case ID", "کیس آئی ڈی", cs.case_id),
            ("Society", "سائٹی", cs.society or "N/A"),
            ("Status", "حالت", cs.status),
            ("Created", "تخلیق ہوا", cs.created_at.strftime('%Y-%m-%d')),
            ("Total Documents", "کُل دستاویزات", str(cs.total_documents)),
        ]

        for en_label, ur_label, value in data:
            self._key_value_row(ur_label if self.language == "ur" else en_label, value)

        self.ln(5)
        self._section_title("Flags by Severity", "شدت کے لحاظ سے فلیگز")
        self._severity_table(cs.flags_by_severity)

        self.ln(5)
        self._section_title("Rule Results", "قاعدے کے نتائج")
        self._rule_results_table(cs.rules_by_result)

    def _severity_table(self, counts: dict):
        """Render severity counts table."""
        self._set_font('B', 9)
        self.set_fill_color(0, 51, 102)
        self.set_text_color(255, 255, 255)

        col_w = [60, 30, 30, 30]

        # Adjust for Urdu
        if self.language == "ur":
            self.cell(col_w[0], 7, "شدت", border=1, fill=True, align='C')
            self.cell(col_w[1], 7, "تعداد", border=1, fill=True, align='C')
            self.cell(col_w[2], 7, "", border=1, fill=True)
            self.cell(col_w[3], 7, "", border=1, fill=True)
        else:
            self.cell(col_w[0], 7, "Severity", border=1, fill=True, align='C')
            self.cell(col_w[1], 7, "Count", border=1, fill=True, align='C')
            self.cell(col_w[2], 7, "", border=1, fill=True)
            self.cell(col_w[3], 7, "", border=1, fill=True)
        self.ln()

        self._set_font('', 9)
        self.set_text_color(0, 0, 0)
        self.set_fill_color(245, 245, 245)

        severities = [
            ("High / اعلی", "high", counts.get('high', 0), (255, 230, 230)),
            ("Medium / درمیانہ", "medium", counts.get('medium', 0), (255, 243, 220)),
            ("Low / کم", "low", counts.get('low', 0), (255, 255, 220)),
        ]

        for i, (label, key, count, color) in enumerate(severities):
            self.set_fill_color(*color)
            self.cell(col_w[0], 6, label, border=1, fill=True)
            self.cell(col_w[1], 6, str(count), border=1, fill=True, align='C')
            self.cell(col_w[2], 6, "", border=1, fill=True)
            self.cell(col_w[3], 6, "", border=1, fill=True)
            self.ln()

    def _rule_results_table(self, counts: dict):
        """Render rule results table."""
        self._set_font('B', 9)
        self.set_fill_color(0, 51, 102)
        self.set_text_color(255, 255, 255)

        if self.language == "ur":
            self.cell(60, 7, "نتیجہ", border=1, fill=True, align='C')
            self.cell(30, 7, "تعداد", border=1, fill=True, align='C')
        else:
            self.cell(60, 7, "Result", border=1, fill=True, align='C')
            self.cell(30, 7, "Count", border=1, fill=True, align='C')
        self.ln()

        self._set_font('', 9)
        self.set_text_color(0, 0, 0)

        results = [
            ("Pass / کامیاب", "pass", counts.get('pass', 0), (230, 255, 230)),
            ("Fail / ناکام", "fail", counts.get('fail', 0), (255, 230, 230)),
            ("Not Checked / چیک نہ ہوا", "not_checked", counts.get('not_checked', 0), (240, 240, 240)),
            ("Error / خرابی", "error", counts.get('error', 0), (255, 240, 240)),
        ]

        for label, key, count, color in results:
            self.set_fill_color(*color)
            self.cell(60, 6, label, border=1, fill=True)
            self.cell(30, 6, str(count), border=1, fill=True, align='C')
            self.ln()

    def add_documents_section(self):
        """Add documents summary section."""
        self.add_page()
        self._section_title("Documents", "دستاویزات")

        # Table header
        self._set_font('B', 8)
        self.set_fill_color(0, 51, 102)
        self.set_text_color(255, 255, 255)

        cols = [30, 25, 40, 25, 25, 25, 20]
        headers = ["Doc ID", "Type", "Filename", "OCR", "Extraction", "Fields", "Conf."]

        for i, (w, h) in enumerate(zip(cols, headers)):
            self.cell(w, 6, h, border=1, fill=True, align='C')
        self.ln()

        self._set_font('', 7)
        self.set_text_color(0, 0, 0)
        self.set_fill_color(245, 245, 245)

        for i, doc in enumerate(self.report_data.documents):
            fill = i % 2 == 0
            self.cell(cols[0], 5, doc.doc_id[:28], border=1, fill=fill)
            self.cell(cols[1], 5, doc.doc_type[:23], border=1, fill=fill)
            self.cell(cols[2], 5, doc.filename[:38], border=1, fill=fill)
            self.cell(cols[3], 5, doc.ocr_status, border=1, fill=fill, align='C')
            self.cell(cols[4], 5, doc.extraction_status, border=1, fill=fill, align='C')
            self.cell(cols[5], 5, str(doc.fields_extracted), border=1, fill=fill, align='C')
            self.cell(cols[6], 5, f"{doc.avg_confidence:.0%}", border=1, fill=fill, align='C')
            self.ln()

    def add_extracted_fields_section(self):
        """Add extracted fields with conflicts (FR-RP-2 side-by-side evidence)."""
        self.add_page()
        self._section_title("Extracted Fields", "نکाले گئے فیلڈز")

        # Show only fields with conflicts first, then others
        conflict_fields = [f for f in self.report_data.extracted_fields if f.has_conflict]
        clean_fields = [f for f in self.report_data.extracted_fields if not f.has_conflict]

        for field in conflict_fields + clean_fields:
            if self.get_y() > 250:
                self.add_page()

            # Field name with conflict indicator
            self._set_font('B', 9)
            if field.has_conflict:
                self.set_text_color(180, 0, 0)
                conflict_mark = " ⚠ CONFLICT" if self.language == "en" else " ⚠ تضاد"
            else:
                self.set_text_color(0, 100, 0)
                conflict_mark = " ✓" if self.language == "en" else " ✓"

            self.cell(0, 6, f"{field.field_name}{conflict_mark}", new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(0, 0, 0)

            # Side-by-side values (FR-RP-2)
            self._set_font('', 8)
            for doc_id, value in field.values.items():
                conf = field.confidences.get(doc_id, 0)
                norm = field.normalized_values.get(doc_id, '')
                doc_type = next((d.doc_type for d in self.report_data.documents if d.doc_id == doc_id), '')

                val_str = str(value)[:60] if value else "—"
                norm_str = f" → {str(norm)[:40]}" if norm and str(norm) != str(value) else ""
                conf_str = f" ({conf:.0%})"

                line = f"  {doc_id[:12]} ({doc_type[:10]}): {val_str}{norm_str}{conf_str}"
                self.cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")

            if field.conflict_details:
                self._set_font('I', 7)
                self.set_text_color(180, 0, 0)
                self.multi_cell(0, 4, f"  Conflict: {field.conflict_details}")
                self.set_text_color(0, 0, 0)

            self.ln(3)

    def add_flags_section(self):
        """Add flags/discrepancies section."""
        self.add_page()
        self._section_title("Flags & Discrepancies", "فلیگز اور تضادات")

        if not self.report_data.flags:
            self._set_font('', 10)
            self.set_text_color(0, 100, 0)
            msg = "کوئی فلیگ نہیں ملے" if self.language == "ur" else "No flags raised"
            self.cell(0, 10, msg, align='C', new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(0, 0, 0)
            return

        # Group by severity
        for severity in ['high', 'medium', 'low']:
            sev_flags = [f for f in self.report_data.flags if f.severity == severity]
            if not sev_flags:
                continue

            # Severity header
            colors = {'high': (180, 0, 0), 'medium': (180, 120, 0), 'low': (120, 120, 0)}
            labels = {'high': 'HIGH / اعلی', 'medium': 'MEDIUM / درمیانہ', 'low': 'LOW / کم'}

            self._set_font('B', 10)
            self.set_fill_color(*colors[severity])
            self.set_text_color(255, 255, 255)
            self.cell(0, 7, f"  {labels[severity]} ({len(sev_flags)} flags)", fill=True, new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(0, 0, 0)
            self.ln(2)

            for flag in sev_flags:
                if self.get_y() > 250:
                    self.add_page()

                # Flag header
                self._set_font('B', 9)
                self.cell(0, 6, f"  {flag.flag_id} | Rule: {flag.rule_id} | Confidence: {flag.confidence:.0%}", new_x="LMARGIN", new_y="NEXT")

                # Title & Description
                self._set_font('', 8)
                self.multi_cell(0, 4, f"  {flag.title}")
                self.multi_cell(0, 4, f"  {flag.description}")

                # Evidence
                if flag.evidence:
                    self._set_font('I', 7)
                    self.set_text_color(80, 80, 80)
                    ev_str = json.dumps(flag.evidence, ensure_ascii=False, indent=2)[:500]
                    self.multi_cell(0, 3, f"  Evidence: {ev_str}")
                    self.set_text_color(0, 0, 0)

                # Next step
                if flag.suggested_next_step:
                    self._set_font('B', 8)
                    self.set_text_color(0, 80, 0)
                    next_label = "اگلا قدم: " if self.language == "ur" else "Next Step: "
                    self.multi_cell(0, 4, f"  {next_label}{flag.suggested_next_step}")
                    self.set_text_color(0, 0, 0)

                self.ln(3)

    def add_rule_results_section(self):
        """Add detailed rule results section (FR-MT-10)."""
        self.add_page()
        self._section_title("Detailed Rule Results", "تفصیلی قاعدے کے نتائج")

        if not self.report_data.rule_results:
            return

        for rule in self.report_data.rule_results:
            if self.get_y() > 260:
                self.add_page()

            # Status color
            status_colors = {
                'pass': (0, 120, 0),
                'fail': (180, 0, 0),
                'not_checked': (120, 120, 0),
                'error': (180, 0, 0),
            }
            status_labels = {
                'pass': 'PASS / کامیاب',
                'fail': 'FAIL / ناکام',
                'not_checked': 'NOT CHECKED / چیک نہ ہوا',
                'error': 'ERROR / خرابی',
            }

            color = status_colors.get(rule.result, (0, 0, 0))
            label = status_labels.get(rule.result, rule.result.upper())

            self._set_font('B', 9)
            self.set_text_color(*color)
            self.cell(0, 6, f"{rule.rule_id}: {label}", new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(0, 0, 0)

            if rule.details:
                self._set_font('', 8)
                self.multi_cell(0, 4, f"  {rule.details}")

            if rule.fields_compared:
                self._set_font('I', 7)
                self.set_text_color(80, 80, 80)
                fields_str = ", ".join(rule.fields_compared)
                compared_label = "مقابلة کردہ فیلڈز: " if self.language == "ur" else "Fields Compared: "
                self.cell(0, 4, f"  {compared_label}{fields_str}", new_x="LMARGIN", new_y="NEXT")
                self.set_text_color(0, 0, 0)

            self.ln(3)

    def _section_title(self, en_title: str, ur_title: str):
        """Add a section title."""
        self._set_font('B', 14)
        self.set_text_color(0, 51, 102)
        title = ur_title if self.language == "ur" else en_title
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")

        # Underline
        self.set_draw_color(0, 51, 102)
        self.set_line_width(0.5)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(5)

    def _key_value_row(self, label: str, value: str):
        """Add a key-value row."""
        self._set_font('B', 9)
        self.set_text_color(80, 80, 80)
        self.cell(50, 6, f"{label}:", new_x="END")
        self._set_font('', 9)
        self.set_text_color(0, 0, 0)
        self.cell(0, 6, str(value), new_x="LMARGIN", new_y="NEXT")


class ReportService:
    """Main report service - orchestrates report generation."""

    def __init__(self):
        self.generator = ReportGenerator()

    async def generate_report(
        self,
        case_id: str,
        format: ReportFormat = ReportFormat.PDF,
        language: str = "en",
    ) -> bytes:
        """Generate report for a case."""
        logger.info(f"Generating {format.value} report for case {case_id} ({language})")

        async for db in get_db():
            report_data = await self.generator.generate_report_data(case_id, db)

            if format == ReportFormat.JSON:
                return self.generator.generate_json(report_data)
            else:
                return self.generator.generate_pdf(report_data, language)

        raise RuntimeError("Database session not available")

    async def get_report_metadata(self, case_id: str) -> dict[str, Any]:
        """Get report metadata without generating full report."""
        async for db in get_db():
            case_result = await db.execute(
                Case.__table__.select().where(Case.case_id == case_id)
            )
            case = case_result.scalar_one_or_none()
            if not case:
                raise ValueError(f"Case not found: {case_id}")

            flags = await matching_service.get_flags(case_id, db)
            rule_results = await matching_service.get_rule_results(case_id, db)

            severity_counts = {"high": 0, "medium": 0, "low": 0}
            for flag in flags:
                severity_counts[flag.severity.value] += 1

            return {
                "case_id": case_id,
                "society": case.society,
                "status": case.status.value,
                "total_flags": len(flags),
                "flags_by_severity": severity_counts,
                "total_rules": len(rule_results),
                "can_generate": True,
            }


# Global instance
report_service = ReportService()