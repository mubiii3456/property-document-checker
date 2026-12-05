"""Vision LLM OCR backend (primary)."""
import asyncio
import base64
import os
import time
from pathlib import Path
from functools import wraps

import httpx
from PIL import Image

from app.config.settings import settings
from app.services.ocr.base import DocumentOCRResult, OCRBackend, OCRResult, ocr_registry
from app.core.logging import logger


def retry_with_backoff(max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
    """Decorator for retrying async functions with exponential backoff."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"All {max_retries} attempts failed for {func.__name__}: {e}")
            raise last_exception
        return wrapper
    return decorator


class VisionLLMOCR(OCRBackend):
    """Vision LLM based OCR (e.g., GPT-4o, Claude 3.5 Sonnet)."""

    @property
    def name(self) -> str:
        return "vision_llm"

    def _encode_image(self, image: Image.Image) -> str:
        """Encode PIL image to base64."""
        import io
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    @retry_with_backoff(max_retries=3, base_delay=1.0)
    async def _call_vision_api(self, base64_image: str, prompt: str) -> dict:
        """Call Vision LLM API with retry logic."""
        api_key = settings.ocr.vision_llm_api_key or os.getenv("VISION_LLM_API_KEY")
        base_url = settings.ocr.vision_llm_base_url or "https://api.openai.com/v1"
        model = settings.ocr.vision_llm_model

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{base64_image}"}
                        }
                    ]
                }
            ],
            "max_tokens": 4000,
            "temperature": 0.1,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    async def process_image(self, image: Image.Image, page_number: int) -> OCRResult:
        """Process a single image using Vision LLM."""
        start_time = time.time()

        # Prepare the prompt for Urdu+English extraction
        prompt = """Extract all text from this property document image.
The document may contain Urdu (Nastaliq script) and English text, possibly mixed.
Return the extracted text with:
1. Full text content
2. Confidence score (0-1)
3. Detected language(s)
4. Bounding boxes for each text region with format: {"text": "...", "bbox": [x1,y1,x2,y2], "confidence": 0.9}

Focus on extracting field values like names, CNIC numbers, plot/khasra numbers, areas, dates, prices."""

        # Encode image
        base64_image = self._encode_image(image)

        # Call Vision LLM API with retry
        result = await self._call_vision_api(base64_image, prompt)

        # Parse response (simplified - actual implementation would parse structured output)
        content = result["choices"][0]["message"]["content"]

        return OCRResult(
            text=content,
            confidence=0.9,  # Vision LLMs typically high confidence
            language="mixed",
            bounding_boxes=[],  # Would need structured output from LLM
            page_number=page_number,
        )

    async def process_pdf(self, pdf_path: str) -> DocumentOCRResult:
        """Process a multi-page PDF."""
        start_time = time.time()

        # Convert PDF pages to images
        import pdfplumber
        pages_results = []

        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                # Render page to image
                page_image = page.to_image(resolution=300).original
                page_result = await self.process_image(page_image, i + 1)
                pages_results.append(page_result)

        processing_time = time.time() - start_time

        return DocumentOCRResult(
            doc_id=Path(pdf_path).stem,
            pages=pages_results,
            total_pages=len(pages_results),
            backend_used=self.name,
            processing_time_seconds=processing_time,
        )

    async def health_check(self) -> bool:
        """Check if Vision LLM API is available."""
        api_key = settings.ocr.vision_llm_api_key or os.getenv("VISION_LLM_API_KEY")
        if not api_key:
            return False

        base_url = settings.ocr.vision_llm_base_url or "https://api.openai.com/v1"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{base_url}/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                return response.status_code == 200
        except Exception:
            return False


# Register if API key is available
if settings.ocr.vision_llm_api_key or os.getenv("VISION_LLM_API_KEY"):
    ocr_registry.register(VisionLLMOCR(), is_primary=True)
