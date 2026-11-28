"""Image preprocessing: deskew, denoise, enhance for OCR."""
import cv2
import numpy as np
from PIL import Image
from typing import Tuple, Optional
from app.core.logging import logger


class ImagePreprocessor:
    """Preprocess images for better OCR accuracy."""

    def __init__(
        self,
        deskew: bool = True,
        denoise: bool = True,
        enhance_contrast: bool = True,
        target_dpi: int = 300,
    ):
        self.deskew = deskew
        self.denoise = denoise
        self.enhance_contrast = enhance_contrast
        self.target_dpi = target_dpi

    def pil_to_cv2(self, image: Image.Image) -> np.ndarray:
        """Convert PIL image to OpenCV format."""
        if image.mode == 'RGBA':
            image = image.convert('RGB')
        return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)

    def cv2_to_pil(self, image: np.ndarray) -> Image.Image:
        """Convert OpenCV image to PIL format."""
        return Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

    def deskew_image(self, image: np.ndarray) -> Tuple[np.ndarray, float]:
        """
        Deskew image using minAreaRect on text contours.
        Returns (deskewed_image, angle).
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Threshold
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            return image, 0.0

        # Get largest contour (assume it's the text block)
        largest_contour = max(contours, key=cv2.contourArea)

        # Get minimum area rectangle
        rect = cv2.minAreaRect(largest_contour)
        angle = rect[2]

        # Correct angle
        if angle < -45:
            angle = 90 + angle

        # Only deskew if angle is significant
        if abs(angle) < 0.5:
            return image, 0.0

        # Rotate image
        (h, w) = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            image, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )

        logger.debug(f"Deskewed image by {angle:.2f} degrees")
        return rotated, angle

    def denoise_image(self, image: np.ndarray) -> np.ndarray:
        """Denoise image using Non-local Means Denoising."""
        # Use fastNlMeansDenoisingColored for color images
        denoised = cv2.fastNlMeansDenoisingColored(
            image, None, h=10, hColor=10, templateWindowSize=7, searchWindowSize=21
        )
        return denoised

    def enhance_contrast_image(self, image: np.ndarray) -> np.ndarray:
        """Enhance contrast using CLAHE (Contrast Limited Adaptive Histogram Equalization)."""
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)

        # Apply CLAHE to L channel
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)

        # Merge and convert back
        enhanced = cv2.merge((l, a, b))
        enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
        return enhanced

    def binarize_image(self, image: np.ndarray) -> np.ndarray:
        """Binarize image for cleaner OCR (optional)."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # Adaptive threshold for varying lighting
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        return cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)

    def resize_to_dpi(self, image: Image.Image, current_dpi: int = 72) -> Image.Image:
        """Resize image to target DPI."""
        if current_dpi >= self.target_dpi:
            return image

        scale = self.target_dpi / current_dpi
        new_size = (int(image.width * scale), int(image.height * scale))
        return image.resize(new_size, Image.Resampling.LANCZOS)

    def preprocess(self, image: Image.Image) -> Tuple[Image.Image, dict]:
        """
        Full preprocessing pipeline.
        Returns (processed_image, metadata).
        """
        metadata = {
            "deskew_angle": 0.0,
            "denoised": False,
            "contrast_enhanced": False,
            "original_size": image.size,
        }

        # Convert to OpenCV
        cv_image = self.pil_to_cv2(image)

        # Deskew
        if self.deskew:
            cv_image, angle = self.deskew_image(cv_image)
            metadata["deskew_angle"] = angle

        # Denoise
        if self.denoise:
            cv_image = self.denoise_image(cv_image)
            metadata["denoised"] = True

        # Enhance contrast
        if self.enhance_contrast:
            cv_image = self.enhance_contrast_image(cv_image)
            metadata["contrast_enhanced"] = True

        # Convert back to PIL
        processed = self.cv2_to_pil(cv_image)
        metadata["processed_size"] = processed.size

        return processed, metadata


def split_pdf_pages(pdf_path: str) -> list[Image.Image]:
    """
    Split multi-page PDF into individual page images.
    FR-OC-1: The system shall split multi-page PDFs into pages and process each page.
    """
    import pdfplumber

    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            # Render page at 300 DPI for good OCR quality
            page_image = page.to_image(resolution=300).original
            pages.append(page_image)

    logger.info(f"Split PDF into {len(pages)} pages: {pdf_path}")
    return pages


def get_pdf_page_count(pdf_path: str) -> int:
    """Get number of pages in PDF."""
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        return len(pdf.pages)


# Global preprocessor instance
preprocessor = ImagePreprocessor()