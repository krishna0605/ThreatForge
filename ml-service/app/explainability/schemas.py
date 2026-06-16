from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


REQUIRED_EXPLANATION_FIELDS = {
    "sample_id",
    "task",
    "dataset",
    "model",
    "prediction",
    "confidence",
    "risk_score",
    "top_features",
    "rule_matches",
    "analyst_explanation",
    "recommended_action",
    "limitations",
}

REQUIRED_TOP_FEATURE_FIELDS = {"feature", "value", "impact", "direction"}


@dataclass(frozen=True)
class TopFeature:
    feature: str
    value: Any
    impact: float
    direction: str
    method: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature": self.feature,
            "value": _json_safe(self.value),
            "impact": float(self.impact),
            "direction": self.direction,
            "method": self.method,
        }


@dataclass(frozen=True)
class RuleMatch:
    rule: str
    score: float
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "score": float(self.score),
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class Explanation:
    sample_id: str
    task: str
    dataset: str
    model: str
    prediction: int
    prediction_label: str
    confidence: float
    risk_score: float
    top_features: list[TopFeature]
    rule_matches: list[RuleMatch] = field(default_factory=list)
    analyst_explanation: str = ""
    recommended_action: str = ""
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "sample_id": self.sample_id,
            "task": self.task,
            "dataset": self.dataset,
            "model": self.model,
            "prediction": int(self.prediction),
            "prediction_label": self.prediction_label,
            "confidence": float(self.confidence),
            "risk_score": float(self.risk_score),
            "top_features": [feature.to_dict() for feature in self.top_features],
            "rule_matches": [match.to_dict() for match in self.rule_matches],
            "analyst_explanation": self.analyst_explanation,
            "recommended_action": self.recommended_action,
            "limitations": list(self.limitations),
        }
        errors = validate_explanation(payload)
        if errors:
            raise ValueError("Invalid explanation payload: " + "; ".join(errors))
        return payload


def validate_explanation(payload: dict[str, Any]) -> list[str]:
    errors = [f"missing required field: {field}" for field in sorted(REQUIRED_EXPLANATION_FIELDS - set(payload))]
    if "top_features" in payload:
        if not isinstance(payload["top_features"], list):
            errors.append("top_features must be a list")
        else:
            for index, feature in enumerate(payload["top_features"]):
                if not isinstance(feature, dict):
                    errors.append(f"top_features[{index}] must be an object")
                    continue
                missing = REQUIRED_TOP_FEATURE_FIELDS - set(feature)
                for field_name in sorted(missing):
                    errors.append(f"top_features[{index}] missing required field: {field_name}")
    if "rule_matches" in payload and not isinstance(payload["rule_matches"], list):
        errors.append("rule_matches must be a list")
    if "limitations" in payload and not isinstance(payload["limitations"], list):
        errors.append("limitations must be a list")
    return errors


def _json_safe(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    return value
