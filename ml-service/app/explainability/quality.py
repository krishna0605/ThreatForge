from __future__ import annotations

from collections import Counter
from typing import Any

from app.explainability.analyst_summary import summary_is_safe


def evaluate_explanation_quality(
    explanations: list[dict[str, Any]],
    selected_count: int,
    method_by_model: dict[str, str],
) -> dict[str, Any]:
    valid = [payload for payload in explanations if _is_valid(payload)]
    coverage = len(valid) / selected_count if selected_count else 0.0
    return {
        "selected_sample_count": selected_count,
        "valid_explanation_count": len(valid),
        "coverage": coverage,
        "top_k_consistency": _top_k_consistency(valid),
        "readability_pass": all(_readability_pass(payload) for payload in valid) if valid else False,
        "limitation_present": all(bool(payload.get("limitations")) for payload in valid) if valid else False,
        "method_used": method_by_model,
    }


def _is_valid(payload: dict[str, Any]) -> bool:
    return bool(payload.get("top_features")) and bool(payload.get("analyst_explanation")) and bool(payload.get("limitations"))


def _top_k_consistency(explanations: list[dict[str, Any]]) -> float:
    if len(explanations) <= 1:
        return 1.0 if explanations else 0.0
    feature_sets = [
        {feature["feature"] for feature in payload.get("top_features", [])[:5]}
        for payload in explanations
    ]
    scores: list[float] = []
    for left_index, left in enumerate(feature_sets):
        for right in feature_sets[left_index + 1 :]:
            union = left | right
            scores.append(len(left & right) / len(union) if union else 0.0)
    return sum(scores) / len(scores) if scores else 0.0


def _readability_pass(payload: dict[str, Any]) -> bool:
    summary = str(payload.get("analyst_explanation", ""))
    return 40 <= len(summary) <= 600 and summary_is_safe(summary)


def global_top_features(explanations: list[dict[str, Any]], limit: int = 10) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    impact_totals: Counter[str] = Counter()
    for payload in explanations:
        for feature in payload.get("top_features", []):
            name = str(feature.get("feature"))
            counter[name] += 1
            impact_totals[name] += abs(float(feature.get("impact", 0)))
    rows = []
    for feature, count in counter.most_common(limit):
        rows.append(
            {
                "feature": feature,
                "count": count,
                "mean_abs_impact": impact_totals[feature] / count if count else 0.0,
            }
        )
    return rows
