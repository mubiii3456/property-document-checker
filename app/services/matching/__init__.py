"""Matching service package - Phase 6: Cross-Document Matching & Red Flags."""
from app.services.matching.rules import MatchingRules
from app.services.matching.service import matching_service

__all__ = ["matching_service", "MatchingRules"]
