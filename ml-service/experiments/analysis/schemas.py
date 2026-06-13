from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AnalysisOptions:
    top_k_errors: int = 25
    threshold_step: float = 0.05
    high_confidence_threshold: float = 0.90
    top_k_case_studies: int = 10


@dataclass(frozen=True)
class ErrorRow:
    sample_id: str
    error_type: str
    true_label: int
    predicted_label: int
    score: float | None
    confidence: float | None
    selected_features: dict[str, Any]
    explanation_top_features: list[str]


@dataclass(frozen=True)
class CaseStudy:
    sample_id: str
    group: str
    true_label: int
    predicted_label: int
    score: float | None
    confidence: float | None
    selected_features: dict[str, Any]
    explanation_available: bool
    explanation_top_features: list[str]
    analyst_interpretation: str
    limitation: str
