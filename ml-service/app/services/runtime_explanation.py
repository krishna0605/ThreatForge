"""Runtime explanation helpers for opt-in research-mode predictions."""
from __future__ import annotations

from typing import Any


LIMITATION = (
    "This runtime explanation is a heuristic decision-support summary, "
    "not proof of malicious activity."
)


def build_runtime_malware_explanation(result: dict[str, Any]) -> dict[str, Any]:
    """Build a lightweight explanation from an existing malware prediction result."""
    features = result.get("features") or {}
    score = _clip(float(result.get("score") or 0) / 100.0)
    confidence = _confidence(result)
    label = str(result.get("label") or "unknown")
    prediction = 1 if label in {"suspicious", "malicious", "high-risk"} or score >= 0.5 else 0
    top_features = _top_features(features, result)

    return {
        "task": "malware_feature_classification",
        "model": "malware_rf_v1",
        "prediction": prediction,
        "prediction_label": label,
        "confidence": confidence,
        "risk_score": score,
        "top_features": top_features,
        "rule_matches": _rule_matches(result),
        "analyst_explanation": _summary(label, prediction, top_features),
        "recommended_action": _recommended_action(prediction),
        "limitations": [LIMITATION],
    }


def _confidence(result: dict[str, Any]) -> float:
    raw = result.get("ml_confidence")
    if raw is None:
        return _clip(float(result.get("score") or 0) / 100.0)
    value = float(raw)
    if value > 1:
        value = value / 100.0
    return _clip(value)


def _top_features(features: dict[str, Any], result: dict[str, Any]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    entropy = _float_or_none(features.get("entropy"))
    if entropy is not None:
        candidates.append(_feature("entropy", entropy, max(0.05, min((entropy - 6.0) / 4.0, 0.45))))

    size = _float_or_none(features.get("size"))
    if size is not None:
        impact = min(size / (20 * 1024 * 1024), 0.25)
        candidates.append(_feature("file_size", size, max(0.02, impact)))

    suspicious_sections = features.get("suspicious_sections")
    if suspicious_sections:
        candidates.append(_feature("suspicious_sections", 1, 0.28))

    suspicious_imports = features.get("suspicious_imports") or []
    if suspicious_imports:
        candidates.append(_feature("suspicious_imports", len(suspicious_imports), min(0.1 + len(suspicious_imports) * 0.05, 0.35)))

    pe_sections = features.get("pe_sections") or []
    high_entropy_sections = [
        section for section in pe_sections
        if isinstance(section, dict) and _float_or_none(section.get("entropy")) is not None and float(section["entropy"]) > 7.5
    ]
    if high_entropy_sections:
        candidates.append(_feature("high_entropy_pe_sections", len(high_entropy_sections), min(0.12 + len(high_entropy_sections) * 0.04, 0.3)))

    for index, reason in enumerate(result.get("reasons") or []):
        candidates.append(_feature(f"heuristic_reason_{index + 1}", reason, 0.08))

    if not candidates:
        candidates.append(_feature("overall_static_score", result.get("score", 0), 0.05))

    candidates.sort(key=lambda item: abs(float(item["impact"])), reverse=True)
    return candidates[:5]


def _feature(name: str, value: Any, impact: float) -> dict[str, Any]:
    direction = "increases_risk" if impact >= 0 else "decreases_risk"
    return {
        "feature": name,
        "value": value,
        "impact": round(float(impact), 4),
        "direction": direction,
        "method": "runtime_feature_reason",
    }


def _rule_matches(result: dict[str, Any]) -> list[dict[str, Any]]:
    matches = []
    for reason in result.get("reasons") or []:
        matches.append({
            "rule": "runtime_static_indicator",
            "description": str(reason),
            "severity": "medium",
        })
    return matches


def _summary(label: str, prediction: int, top_features: list[dict[str, Any]]) -> str:
    if top_features:
        names = ", ".join(feature["feature"] for feature in top_features[:3])
    else:
        names = "the available static indicators"
    if prediction:
        return f"The sample was marked {label} because {names} increased the risk score."
    return f"The sample was marked {label} because the available static indicators did not strongly increase the risk score."


def _recommended_action(prediction: int) -> str:
    if prediction:
        return "Review static indicators and validate the sample in a controlled analysis environment."
    return "Keep the sample for context if it came from a suspicious source, but do not treat this result as definitive."


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clip(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 4)
