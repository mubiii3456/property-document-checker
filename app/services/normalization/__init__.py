"""Normalization module - Phase 5."""
from app.services.normalization.area import area_converter
from app.services.normalization.dates import date_parser
from app.services.normalization.names import name_normalizer
from app.services.normalization.plot_khasra import plot_khasra_normalizer
from app.services.normalization.service import normalization_service
from app.services.normalization.urdu_digits import urdu_digit_converter

__all__ = [
    "normalization_service",
    "urdu_digit_converter",
    "name_normalizer",
    "area_converter",
    "date_parser",
    "plot_khasra_normalizer",
]
