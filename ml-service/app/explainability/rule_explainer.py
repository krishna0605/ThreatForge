from __future__ import annotations

from typing import Any

import pandas as pd

from app.explainability.schemas import RuleMatch, TopFeature


RULE_COLUMNS = {
    "rule_match_score": "Rule match score",
    "yara_score": "YARA score",
    "yara_matches": "YARA matches",
    "rule_matches": "Rule matches",
    "suspicious_imports": "Suspicious imports",
    "suspicious_sections": "Suspicious sections",
    "packer_score": "Packer-like indicators",
    "entropy": "High entropy",
    "chi_square": "Chi-square stego signal",
    "lsb_ratio": "LSB ratio signal",
    "lsb_ones_ratio_deviation": "LSB deviation signal",
}

RISK_COMPONENT_COLUMNS = {
    "model_confidence": "Model confidence",
    "rule_match_score": "Rule match score",
    "severity_context": "Severity context",
    "anomaly_score": "Anomaly score",
    "threat_intel_score": "Threat intelligence score",
    "risk_score": "Hybrid risk score",
}


def explain_rules(row: pd.Series, prediction_row: pd.Series | None = None) -> tuple[list[RuleMatch], list[TopFeature]]:
    matches: list[RuleMatch] = []
    top_features: list[TopFeature] = []
    for column, label in RULE_COLUMNS.items():
        if column not in row.index:
            continue
        score = _score(column, row[column])
        if score <= 0:
            continue
        matches.append(RuleMatch(rule=label, score=score, evidence=f"{column}={row[column]}"))
        top_features.append(
            TopFeature(
                feature=column,
                value=row[column],
                impact=score,
                direction="increases_risk",
                method="rule",
            )
        )

    if prediction_row is not None:
        for suffix, label in RISK_COMPONENT_COLUMNS.items():
            candidate = _prediction_component(prediction_row, suffix)
            if candidate is None:
                continue
            column_name, value = candidate
            score = _score(column_name, value)
            top_features.append(
                TopFeature(
                    feature=suffix,
                    value=value,
                    impact=score,
                    direction="increases_risk" if score > 0 else "neutral",
                    method="hybrid_component",
                )
            )
    return matches, _dedupe_features(top_features)


def _prediction_component(prediction_row: pd.Series, suffix: str) -> tuple[str, Any] | None:
    for column in prediction_row.index:
        if str(column).endswith(f"_{suffix}"):
            return str(column), prediction_row[column]
    return None


def _score(column: str, value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    if column == "entropy":
        return max(0.0, min(1.0, (numeric - 6.5) / 1.5))
    if numeric > 1:
        return min(1.0, numeric / 10.0)
    return max(0.0, min(1.0, numeric))


def _dedupe_features(features: list[TopFeature]) -> list[TopFeature]:
    seen: set[str] = set()
    result: list[TopFeature] = []
    for feature in sorted(features, key=lambda item: abs(item.impact), reverse=True):
        if feature.feature in seen:
            continue
        seen.add(feature.feature)
        result.append(feature)
    return result
