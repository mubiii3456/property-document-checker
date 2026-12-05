#!/usr/bin/env python
"""Seed script to populate knowledge base with initial data for Phase 8."""
import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.rag.service import rag_service
from app.config.settings import settings


KNOWLEDGE_DOCS = [
    # Glossary Terms - English
    {
        "title": "Glossary: Sale Deed",
        "content": """A Sale Deed (بائنامہ) is a legal document that transfers ownership of a property from the seller to the buyer. It must be registered with the relevant sub-registrar office. Key elements include: seller and buyer details (name, CNIC, father's name), property description (plot number, khasra number, area, location), sale consideration, payment details, and encumbrance declarations. The deed must be executed on stamp paper of appropriate value and attested by two witnesses.""",
        "language": "en",
        "society": None,
        "source": "Property Law Reference",
        "version": "1.0",
    },
    {
        "title": "Glossary: Fard",
        "content": """A Fard (فرد) is an official land record extract issued by the Revenue Department (Patwari). It shows the current ownership, area, location (khasra/khata/khewat numbers), and any encumbrances on the property. It is the primary document for verifying land ownership in Pakistan. A Fard is typically valid for 6 months from issuance. Key fields: owner name, father's name, khasra number, khata number, khewat number, area, land type, and encumbrance status.""",
        "language": "en",
        "society": None,
        "source": "Revenue Department Guidelines",
        "version": "1.0",
    },
    {
        "title": "Glossary: Mutation (Intikal)",
        "content": """Mutation (انتقال) is the process of updating land revenue records to reflect a change in ownership after a sale, inheritance, or gift. The Mutation decree (Intikal) is issued by the Revenue Officer (Tehsildar) after verifying the Sale Deed. It records the previous owner, new owner, date of transfer, and mutation number. A certified copy of the Mutation is required for property transactions. Without mutation, the new owner's name will not appear in official records.""",
        "language": "en",
        "society": None,
        "source": "Revenue Department Guidelines",
        "version": "1.0",
    },
    {
        "title": "Glossary: NOC (No Objection Certificate)",
        "content": """An NOC (لا تعارض شهادة) is issued by a housing society, cantonment board, or development authority confirming they have no objection to the transfer of property. It verifies that all society dues are paid, the plot is not disputed, and the transfer complies with society rules. NOCs typically have a validity period (e.g., 90 days). Required for properties in private housing societies (DHA, Bahria Town, etc.).""",
        "language": "en",
        "society": None,
        "source": "Housing Society Regulations",
        "version": "1.0",
    },
    {
        "title": "Glossary: Khasra Number",
        "content": """A Khasra Number (خصرہ نمبر) is a unique survey number assigned to a specific land parcel in the revenue records. It identifies the exact piece of land within a village/mouza. Multiple khasras can make up one khata (holding). Khasra numbers are essential for property identification and must match across all documents (Fard, Sale Deed, Mutation). Format varies by region but typically includes the village/mouza code and a sequential number.""",
        "language": "en",
        "society": None,
        "source": "Revenue Department Guidelines",
        "version": "1.0",
    },
    {
        "title": "Glossary: Khata Number",
        "content": """A Khata Number (کھتہ نمبر) represents a landholding account in the revenue records. It groups one or more Khasra numbers under a single owner's name. The Khata shows the total area owned by a person in a specific village/mouza. It is used for land revenue assessment and ownership verification. Khata number must be consistent across Fard, Mutation, and other revenue documents.""",
        "language": "en",
        "society": None,
        "source": "Revenue Department Guidelines",
        "version": "1.0",
    },
    {
        "title": "Glossary: Khewat Number",
        "content": """A Khewat Number (کھوت نمبر) is the proprietary holding number in the revenue records. It identifies the ownership share in a khata. Multiple khewats can exist within one khata representing different owners' shares. Khewat number is crucial for identifying co-ownership and share percentages. Must match across all revenue documents for accurate ownership verification.""",
        "language": "en",
        "society": None,
        "source": "Revenue Department Guidelines",
        "version": "1.0",
    },
    {
        "title": "Glossary: Marla",
        "content": """A Marla (مرلہ) is a traditional unit of area measurement used in Pakistan and India. 1 Marla = 272.25 square feet = 25.29 square meters (standard Pakistan marla). 20 Marlas = 1 Kanal. Note: There are variations - the 'small marla' (225 sq ft) used in some regions. Always verify which marla standard is used in the document. Area conversion to square meters is essential for cross-document comparison.""",
        "language": "en",
        "society": None,
        "source": "Measurement Standards",
        "version": "1.0",
    },
    {
        "title": "Glossary: Kanal",
        "content": """A Kanal (کنال) is a traditional unit of area measurement. 1 Kanal = 20 Marlas = 5,445 square feet = 505.86 square meters. Commonly used for larger land parcels in Punjab and Khyber Pakhtunkhwa. 1 Acre = 8 Kanals. Area must be converted to standard units (sqm) for accurate comparison across documents.""",
        "language": "en",
        "society": None,
        "source": "Measurement Standards",
        "version": "1.0",
    },
    {
        "title": "Glossary: Encumbrance",
        "content": """An Encumbrance (قید/رھن) is a claim, lien, mortgage, or legal liability attached to a property. Common types: mortgage (رهن), court stay order (استدعاء), government acquisition (حکومتی قبضہ), litigation (مقدمہ), unpaid taxes/dues. The Fard shows encumbrance status. A Sale Deed must acknowledge any existing encumbrances. Undisclosed encumbrances are a major red flag (BR-04, BR-06). Buyer should verify encumbrance status before purchase.""",
        "language": "en",
        "society": None,
        "source": "Property Law Reference",
        "version": "1.0",
    },
    {
        "title": "Procedure: Property Verification Checklist",
        "content": """Standard property verification checklist for Pakistan:
1. Obtain current Fard (not older than 6 months)
2. Verify seller's CNIC matches Fard owner name
3. Check for encumbrances on Fard
4. Verify Sale Deed is on proper stamp paper
5. Confirm mutation has been initiated/completed
6. Obtain NOC from housing society (if applicable)
7. Cross-check plot/khasra/khata/khewat numbers across all documents
8. Verify area consistency (within 5% tolerance)
9. Check date sequence: Mutation/NOC date <= Sale Deed registration date
10. Verify all dues/taxes paid (society, government)
11. Physical inspection of property
12. Legal opinion from qualified lawyer""",
        "language": "en",
        "society": None,
        "source": "Property Verification Guidelines",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Owner Name Mismatch (BR-01)",
        "content": """BR-01: Owner Name Mismatch (Sale Deed vs Fard) - HIGH severity.
The seller name in the Sale Deed must exactly match the owner name in the Fard. Even minor spelling differences can indicate fraud or identity issues. Common causes: name spelling variations (Mohammad vs Muhammad), missing father's name, use of honorifics (Sheikh, Syed, Malik), name changes after marriage. Action: Verify with CNIC, NADRA records, and affidavits if needed. Never proceed without resolution.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Owner Name Fuzzy Mismatch (BR-02)",
        "content": """BR-02: Owner Name Fuzzy Mismatch (Sale Deed vs Mutation/NOC) - HIGH severity.
The seller/buyer name in Sale Deed should fuzzy-match (85% similarity threshold) with Mutation and NOC records. This catches transliteration differences (Urdu to English), honorific variations, and minor spelling errors. Threshold is configurable. Action: Verify name consistency across all documents. Obtain affidavits for any variations.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Area Discrepancy (BR-03, BR-05)",
        "content": """BR-03: Area Discrepancy (Fard vs Sale Deed) - HIGH severity. BR-05: Area Discrepancy (Mutation vs Sale Deed) - MEDIUM severity.
Area must match within 5% tolerance after unit conversion to square meters. Common causes: different measurement standards (marla vs kanal vs sqft), boundary disputes, encroachments, measurement errors, unit conversion mistakes. Action: Physical measurement by licensed surveyor. Verify unit conversion (1 Marla = 272.25 sq ft). Check for encroachments.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Encumbrance Conflict (BR-04, BR-06)",
        "content": """BR-04: Encumbrance Conflict (Fard shows encumbrance, Sale Deed doesn't acknowledge) - HIGH severity. BR-06: Encumbrance Acknowledgment Missing - MEDIUM severity.
If Fard shows any encumbrance (mortgage, stay order, litigation, government acquisition), the Sale Deed MUST explicitly acknowledge it. Failure to disclose is fraud. Action: Obtain encumbrance clearance certificates. Verify with bank (for mortgages), court (for stay orders), revenue office (for government claims). Never purchase encumbered property without clearance.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Date Order Violation (BR-07)",
        "content": """BR-07: Date Order Violation (Mutation/NOC before Sale Deed) - MEDIUM severity.
Mutation date and NOC date must be BEFORE or equal to Sale Deed registration date. Mutation after sale indicates improper sequence. NOC after sale suggests society wasn't informed. Common causes: backdated documents, delayed mutation processing, society NOC obtained after sale. Action: Verify actual dates with issuing authorities. Check for document tampering.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Plot/Khasra Mismatch (BR-10)",
        "content": """BR-10: Plot/Khasra Mismatch - LOW severity.
Plot number and Khasra number must match across ALL documents (Sale Deed, Fard, Mutation, NOC). Mismatch indicates wrong property being sold or document errors. Uses fuzzy matching (90% threshold) for plot numbers. Action: Verify with revenue records (Patwari). Physical site visit. Cross-check with society map.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    {
        "title": "Red Flag: Low Confidence Extraction (BR-11)",
        "content": """BR-11: Low Confidence Extraction - LOW severity.
Fields extracted with confidence below 75% are flagged. This indicates OCR quality issues, handwritten text, poor scan quality, or unusual document formats. Common affected fields: Urdu handwritten names, old revenue records, damaged documents. Action: Manual verification of low-confidence fields. Re-scan documents at higher resolution. Use alternative OCR backend.""",
        "language": "en",
        "society": None,
        "source": "Business Rules - PDC System",
        "version": "1.0",
    },
    # Urdu Versions
    {
        "title": " 단어집: بائنامہ (Sale Deed)",
        "content": """بائنامہ (Sale Deed) ایک قانونی دستاویز ہے جو ملکیت کو بیچنے والے سے خرریدار کو منتقل کرتی ہے۔ اسے متعلقہ سب رجیسٹرار آفس میں رجیسٹرڈ ہونا چاہیے۔ کلیدی اجزاء: بیچنے والے اور خرریدار کی تفصیلات (نام، شناختی کارڈ، والد کا نام)، جائیداد کی تفصیل (پلاٹ نمبر، خصرہ نمبر، رقبہ، مقام)، بیع معاوضہ، ادائیگی کی تفصیلات، اور قید/رھن کے اعلانات۔ بائنامہ موزوں قدر کے اسٹیمپ پیپر پر نکالنا چاہیے اور دو گواہوں کی تصدیق ہونی چاہیے۔""",
        "language": "ur",
        "society": None,
        "source": "Property Law Reference (Urdu)",
        "version": "1.0",
    },
    {
        "title": " 단어집: فرد (Fard)",
        "content": """فرد (Fard) مالویہ ڈپارٹمنٹ (پٹواری) کی جانب سے جاری کردہ آراضی کا افیشل ریکارڈ اکستریکٹ ہے۔ یہ موجودہ ملکیت، رقبہ، مقام (خصرہ/کھتہ/کھوت نمبرز)، اور جائیداد پر کسی بھی قید/رھن کو ظاہر کرتا ہے۔ یہ پاکستان میں زمین کی ملکیت کی توثیق کے لیے بنیادی دستاویز ہے۔ ایک فرد عام طور پر جاری ہونے کی تاریخ سے 6 ماہ تک درست رہتی ہے۔ کلیدی فیلڈز: مالک کا نام، والد کا نام، خصرہ نمبر، کھتہ نمبر، کھوت نمبر، رقبہ، ارضی نوع، اور قید کی حالت۔""",
        "language": "ur",
        "society": None,
        "source": "Revenue Department Guidelines (Urdu)",
        "version": "1.0",
    },
    {
        "title": " 단어집: انتقال (Mutation)",
        "content": """"انتقال" (Mutation) زمین کے مالویہ ریکارڈ کو اپ ڈیٹ کرنے کا عمل ہے تاکہ فروخت، وراثت، یا ہبہ کے بعد ملکیت کی تبدیلی ظاہر ہو سکے۔ انتقال کا فیصلہ (انقلاب) رینو افسر (تہسیلدار) کی جانب سے بائنامہ کی توثیق کے بعد جاری ہوتا ہے۔ اس میں سابقہ مالک، نئے مالک، نقل کی تاریخ، اور انقلاب نمبر درج ہوتا ہے۔ انتقال کی تصدیق شدہ کاپی جائیداد کے لین دین کے لیے ضروری ہے۔ بغیر انتقال کے نئے مالک کا نام افیشل ریکارڈ میں نہیں آئے گا۔""",
        "language": "ur",
        "society": None,
        "source": "Revenue Department Guidelines (Urdu)",
        "version": "1.0",
    },
    {
        "title": " 단어집: ان او سی (NOC)",
        "content": """ان او سی (NOC) ہاؤسنگ سوسائٹی، کینٹمنٹ بورڈ، یا ڈویلپمنٹ اتھارٹی کی جانب سے جاری کی جاتی ہے جس سے يہ تصدیق ہوتی ہے کہ انہیں جائیداد کے انتقال پر کوئی اعتراض نہیں۔ یہ تصدیق کرتا ہے کہ تمام سوسائٹی کی رقم ادا ہو چکی ہے، پلاٹ متنازع نہیں، اور انتقال سوسائٹی کے قوانین کے مطابق ہے۔ ان او سیز کی عام طور پر ایک درست النشاط کا وقت ہوتا ہے (مثال کے طور پر، 90 دن)۔ پرائیویٹ ہاؤسنگ سوسائٹیز (ڈی ایچ اے، بحریہ ٹاؤن، وغیرہ) میں جائیدادوں کے لیے ضروری ہے۔""",
        "language": "ur",
        "society": None,
        "source": "Housing Society Regulations (Urdu)",
        "version": "1.0",
    },
    {
        "title": "Red Flag Explained: Owner Name Mismatch (Urdu)",
        "content": """BR-01: مالک کے نام میں عدم مماثلت (بائنامہ اور فرد) - اعلی شدت۔
بائنامہ میں بیچنے والے کا نام بالکل اندیزہ سے ملنا چاہیے جو فرد میں مالک کا نام ہے۔ حتیٰ کہ معمولی املا کی تفاوت بھی فرض یا شناخت کے مسائل کا اشارہ کر سکتی ہے۔ عام اسباب: نام کی املا میں تبدیلی (محمد برخلاف محمد)، والد کا نام نہ ہونا، لکبوں کا استعمال (شیخ، سید، ملک)، شادی کے بعد نام کی تبدیلی۔ اقدام: شناختی کارڈ، نادرا ریکارڈ، اور حلفی بیانہوں سے توثیق کریں۔ بغیر حل کے کبھی آگے نہ بڑھیں۔""",
        "language": "ur",
        "society": None,
        "source": "Business Rules - PDC System (Urdu)",
        "version": "1.0",
    },
    {
        "title": "Red Flag Explained: Area Discrepancy (Urdu)",
        "content": """BR-03: رقبے میں فرق (فرد برخلاف بائنامہ) - اعلی شدت۔ BR-05: رقبے میں فرق (انتقال برخلاف بائنامہ) - درمیانہ شدت۔
رقبہ 5% برداشت کے اندر ملنا چاہیے اسکوئر میٹرز میں یونٹ کنورژن کے بعد۔ عام اسباب: مختلف پیمانے کے معیارات (مرلہ برخلاف کانل برخلاف اسکوائر فوٹ)، حد بندی کے تنازع، قبضے، پیمائش کی غلطیاں، یونٹ کنورژن کی غلطیاں۔ اقدام: لائسنس یافتہ سرویئر کی جانب سے جسمانی پیمائش۔ یونٹ کنورژن کی توثیق کریں (1 مرلہ = 272.25 اسکوائر فوٹ)۔ قبضوں کی جانچ کریں۔""",
        "language": "ur",
        "society": None,
        "source": "Business Rules - PDC System (Urdu)",
        "version": "1.0",
    },
    {
        "title": "Red Flag Explained: Encumbrance Conflict (Urdu)",
        "content": """BR-04: قید/رھن کا تضاد (فرد ظاہر کرتا ہے، بائنامہ تسلیم نہیں کرتا) - اعلی شدت۔ BR-06: قید/رھن کی تسلیم گم - درمیانہ شدت۔
اگر فرد کسی بھی قید/رھن (گھرانا، کورٹ اسٹے آڈر، حکومت کا قبضہ، مقدمہ، ادا نہ شدہ ٹیکس/بکایا) دکھاتا ہے، تو بائنامہ کو اس کو صریح طور پر تسلیم کرنا چاہیے۔ عدم اظہار فراع ہے۔ اقدام: قید/رھن کلئیرنس سرٹیفیقٹس حاصل کریں۔ بینک سے توثیق کریں (گھرانے کے لیے)، کورٹ سے (اسٹے آڈرز کے لیے)، مالویہ آفس سے (حکومتی دعووں کے لیے)۔ کبھی بھی بغیر کلئیرنس قید شدہ جائیداد نہ خریدیں۔""",
        "language": "ur",
        "society": None,
        "source": "Business Rules - PDC System (Urdu)",
        "version": "1.0",
    },
]


async def seed_knowledge_base():
    """Populate knowledge base with initial documents."""
    print(f"Seeding knowledge base with {len(KNOWLEDGE_DOCS)} documents...")

    for doc in KNOWLEDGE_DOCS:
        try:
            kb_id = rag_service.add_knowledge_document(
                title=doc["title"],
                content=doc["content"],
                language=doc["language"],
                society=doc["society"],
                source=doc["source"],
                version=doc["version"],
            )
            print(f"  ✓ Added: {doc['title']} (kb_id: {kb_id})")
        except Exception as e:
            print(f"  ✗ Failed: {doc['title']} - {e}")

    # Print stats
    stats = rag_service.vector_store.get_collection_stats()
    print(f"\nKnowledge base stats:")
    print(f"  Total documents: {stats['total_documents']}")
    print(f"  Collection: {stats['collection_name']}")
    print(f"  Embedding model: {stats['embedding_model']}")

    print("\nSeeding complete!")


if __name__ == "__main__":
    asyncio.run(seed_knowledge_base())