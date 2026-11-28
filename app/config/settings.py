"""Application configuration using Pydantic Settings."""
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database configuration."""
    host: str = "localhost"
    port: int = 5432
    user: str = "postgres"
    password: str = "postgres"
    name: str = "pdc"

    @property
    def url(self) -> str:
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


class OCRSettings(BaseSettings):
    """OCR backend configuration."""
    primary_backend: str = "vision_llm"  # vision_llm, paddleocr, tesseract
    fallback_backends: List[str] = ["paddleocr", "tesseract"]
    vision_llm_api_key: Optional[str] = None
    vision_llm_base_url: Optional[str] = None
    vision_llm_model: str = "gpt-4o"
    paddleocr_lang: List[str] = ["ur", "en"]
    tesseract_lang: str = "urd+eng"
    confidence_threshold: float = 0.75


class RAGSettings(BaseSettings):
    """RAG/Knowledge Assistant configuration."""
    embedding_model: str = "BAAI/bge-m3"
    embedding_device: str = "cpu"
    vector_store_path: str = "./data/chroma"
    collection_name: str = "pdc_knowledge"
    top_k: int = 5
    similarity_threshold: float = 0.7
    llm_model: str = "gpt-4o"
    llm_api_key: Optional[str] = None
    llm_base_url: Optional[str] = None


class StorageSettings(BaseSettings):
    """File storage configuration."""
    upload_dir: str = "./data/uploads"
    max_file_size_mb: int = 10
    max_files_per_case: int = 10
    allowed_extensions: List[str] = [".pdf", ".jpg", ".jpeg", ".png"]
    encrypt_at_rest: bool = False
    delete_after_session: bool = True
    session_timeout_hours: int = 24


class SecuritySettings(BaseSettings):
    """Security configuration."""
    secret_key: str = Field(default="dev-secret-change-in-production-must-be-32-chars-min", min_length=32)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cnic_mask_digits: int = 4  # Show last 4 digits only


class MatchingSettings(BaseSettings):
    """Cross-document matching configuration."""
    name_fuzzy_threshold: float = 0.85
    area_tolerance_percent: float = 5.0
    encumbrance_check_enabled: bool = True
    date_order_check_enabled: bool = True


class Settings(BaseSettings):
    """Main application settings."""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_nested_delimiter="__",
    )

    app_name: str = "Property Document Checker"
    app_version: str = "0.1.0"
    debug: bool = True
    api_prefix: str = "/api/v1"

    database: DatabaseSettings = DatabaseSettings()
    ocr: OCRSettings = OCRSettings()
    rag: RAGSettings = RAGSettings()
    storage: StorageSettings = StorageSettings()
    security: SecuritySettings = SecuritySettings()
    matching: MatchingSettings = MatchingSettings()

    # Unit conversion table (marla to sq ft) - configurable per region
    unit_conversion: dict = Field(default_factory=lambda: {
        "marla": 272.25,  # Standard Pakistan marla
        "kanal": 5445.0,  # 20 marla
        "sqft": 1.0,
        "sqyd": 9.0,
        "sqm": 10.764,
    })

    # Red flag severity thresholds
    flag_severity: dict = Field(default_factory=lambda: {
        "high": {"color": "red", "priority": 1},
        "medium": {"color": "orange", "priority": 2},
        "low": {"color": "yellow", "priority": 3},
    })

    # Business rule thresholds (configurable per FR-AD-1)
    business_rules: dict = Field(default_factory=lambda: {
        "BR-01": {"enabled": True, "severity": "high"},
        "BR-02": {"enabled": True, "severity": "high", "fuzzy_threshold": 0.85},
        "BR-03": {"enabled": True, "severity": "high"},
        "BR-04": {"enabled": True, "severity": "high"},
        "BR-05": {"enabled": True, "severity": "medium", "tolerance": 5.0},
        "BR-06": {"enabled": True, "severity": "medium"},
        "BR-07": {"enabled": True, "severity": "medium", "months": 12},
        "BR-08": {"enabled": True, "severity": "medium"},
        "BR-09": {"enabled": True, "severity": "medium"},
        "BR-10": {"enabled": True, "severity": "low", "fuzzy_threshold": 0.90},
        "BR-11": {"enabled": True, "severity": "low", "confidence_threshold": 0.75},
    })


# Global settings instance
settings = Settings()