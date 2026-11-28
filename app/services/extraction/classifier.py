"""Document classifier - identifies document type from OCR text."""
import re
from enum import Enum
from typing import Optional, Dict, Any
from dataclasses import dataclass
from app.core.logging import logger
from app.models.document import DocumentType


class ClassificationMethod(str, Enum):
    """Method used for classification."""
    KEYWORD = "keyword"
    LLM = "llm"
    HYBRID = "hybrid"


@dataclass
class ClassificationResult:
    """Result of document classification."""
    doc_type: DocumentType
    confidence: float
    method: ClassificationMethod
    matched_keywords: list[str]
    reasoning: str


class DocumentClassifier:
    """
    Classify documents as sale deed, fard, mutation, NOC, or unknown.

    FR-EX-1: The system shall classify each document as sale deed, fard,
    mutation, NOC or unknown.
    """

    # Keywords for each document type (Urdu + English)
    KEYWORDS = {
        DocumentType.SALE_DEED: {
            "en": [
                "sale deed", "registry", "transfer of ownership",
                "seller", "buyer", "purchase", "consideration",
                "sub registrar", "registration", "executed",
                "vendor", "vendee", "conveyance"
            ],
            "ur": [
                "بیع نامہ", "رجسٹری", "مالکیت کا انتقال",
                "فروخت", "خریدار", "بائع", "معاہدہ",
                "سب رجیسٹرار", "انwikkار نامہ"
            ]
        },
        DocumentType.FARD: {
            "en": [
                "fard", "record of rights", "khata", "khewat",
                "khasra", "owner", "land record", "revenue record",
                "patwari", "tehsil", "encumbrance", "mortgage",
                "cultivator", "possession"
            ],
            "ur": [
                "فرد", "ملکیت کا ریکارڈ", "کھتہ", "کھیوٹ",
                "کھسرہ", "مالک", "زملی ریکارڈ", "ماحصل ریکارڈ",
                "پٹواری", "تحصیل", "قرض", "گروی",
                "کاشتکار", "قبضہ"
            ]
        },
        DocumentType.MUTATION: {
            "en": [
                "mutation", "inteqal", "intiqal", "transfer of title",
                "previous owner", "new owner", "mutation number",
                "revenue officer", "mutation entry", "attested"
            ],
            "ur": [
                "انتقال", "انتیqal", "ملکیت کا انتقال",
                "پچھلا مالک", "نیا مالک", "انتقال نمبر",
                "ماحصل افسر", "انتقال داخلہ", "تصدیق شدہ"
            ]
        },
        DocumentType.NOC: {
            "en": [
                "no objection certificate", "noc", "society",
                "housing society", "no dues", "clearance",
                "development authority", "allotment", "possession letter"
            ],
            "ur": [
                "ک کوئی اعتراض نہیں", "این او سی", "سوسائٹی",
                "ہاؤسنگ سوسائٹی", "کوئی بکایہ نہیں", "کلیرنس",
                "ڈویلپمنٹ اتھارٹی", "الاسمینٹ", "قبضہ نامہ"
            ]
        },
    }

    def __init__(self):
        self._compiled_patterns = self._compile_patterns()

    def _compile_patterns(self) -> Dict[DocumentType, list[re.Pattern]]:
        """Compile regex patterns for keyword matching."""
        patterns = {}
        for doc_type, langs in self.KEYWORDS.items():
            patterns[doc_type] = []
            for lang, keywords in langs.items():
                for kw in keywords:
                    # Word boundary pattern for better matching
                    pattern = re.compile(rf'\b{re.escape(kw)}\b', re.IGNORECASE)
                    patterns[doc_type].append(pattern)
        return patterns

    def classify_by_keywords(self, text: str) -> ClassificationResult:
        """Classify using keyword matching."""
        text_lower = text.lower()
        scores = {}
        matched_keywords = {}

        for doc_type, patterns in self._compiled_patterns.items():
            matches = []
            for pattern in patterns:
                if pattern.search(text_lower):
                    matches.append(pattern.pattern)
            scores[doc_type] = len(matches)
            matched_keywords[doc_type] = matches

        # Find best match
        if not scores or max(scores.values()) == 0:
            return ClassificationResult(
                doc_type=DocumentType.UNKNOWN,
                confidence=0.0,
                method=ClassificationMethod.KEYWORD,
                matched_keywords=[],
                reasoning="No matching keywords found for any document type"
            )

        best_type = max(scores, key=scores.get)
        max_score = scores[best_type]
        total_keywords = sum(len(p) for p in self._compiled_patterns.values())

        # Confidence based on keyword match ratio
        confidence = min(max_score / 5.0, 1.0)  # Normalize

        return ClassificationResult(
            doc_type=best_type,
            confidence=confidence,
            method=ClassificationMethod.KEYWORD,
            matched_keywords=matched_keywords[best_type],
            reasoning=f"Matched {max_score} keywords for {best_type.value}"
        )

    async def classify_with_llm(self, text: str, ocr_backend) -> ClassificationResult:
        """Classify using Vision LLM (to be implemented with OCR backend)."""
        # This would use the Vision LLM to classify
        # For now, return unknown with low confidence
        return ClassificationResult(
            doc_type=DocumentType.UNKNOWN,
            confidence=0.1,
            method=ClassificationMethod.LLM,
            matched_keywords=[],
            reasoning="LLM classification not yet implemented"
        )

    async def classify(self, text: str, ocr_backend=None) -> ClassificationResult:
        """
        Classify document using hybrid approach.

        FR-EX-1: The system shall classify each document as sale deed, fard,
        mutation, NOC or unknown.
        """
        # Try keyword first (fast, no API cost)
        keyword_result = self.classify_by_keywords(text)

        # If high confidence, return early
        if keyword_result.confidence >= 0.7:
            logger.info(f"Document classified as {keyword_result.doc_type.value} "
                       f"(confidence: {keyword_result.confidence:.2f}) via keywords")
            return keyword_result

        # Otherwise, try LLM if available
        if ocr_backend and hasattr(ocr_backend, 'classify_document'):
            try:
                llm_result = await ocr_backend.classify_document(text)
                if llm_result.confidence > keyword_result.confidence:
                    logger.info(f"Document classified as {llm_result.doc_type.value} "
                               f"(confidence: {llm_result.confidence:.2f}) via LLM")
                    return llm_result
            except Exception as e:
                logger.warning(f"LLM classification failed: {e}")

        # Return keyword result as fallback
        logger.info(f"Document classified as {keyword_result.doc_type.value} "
                   f"(confidence: {keyword_result.confidence:.2f}) via keyword fallback")
        return keyword_result


# Global classifier instance
document_classifier = DocumentClassifier()