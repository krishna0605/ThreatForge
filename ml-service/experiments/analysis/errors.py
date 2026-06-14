from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def error_tables(
    context: dict[str, Any],
    top_k_errors: int = 25,
    high_confidence_threshold: float = 0.90,
) -> dict[str, pd.DataFrame]:
    frame = _analysis_frame(context)
    false_positives = (
        frame[(frame["true_label"] == 0) & (frame["predicted_label"] == 1)]
        .sort_values("confidence", ascending=False)
        .head(top_k_errors)
    )
    false_negatives = (
        frame[(frame["true_label"] == 1) & (frame["predicted_label"] == 0)]
        .sort_values("confidence", ascending=False)
        .head(top_k_errors)
    )
    high_errors = _high_confidence_errors(frame, high_confidence_threshold).head(top_k_errors)
    return {
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "high_confidence_errors": high_errors,
        "class_confusion": class_confusion(context),
    }


def class_confusion(context: dict[str, Any]) -> pd.DataFrame:
    test = context["test"]
    predictions = context["predictions"][context["prediction_column"]].astype(int)
    if "target_multiclass" not in test.columns:
        return pd.DataFrame(columns=["true_class", "predicted_binary", "count"])
    rows = (
        pd.DataFrame(
            {
                "true_class": test["target_multiclass"].astype(str),
                "predicted_binary": predictions.map({0: "benign", 1: "attack"}),
            }
        )
        .value_counts(["true_class", "predicted_binary"])
        .reset_index(name="count")
        .sort_values(["true_class", "count"], ascending=[True, False])
    )
    return rows


def _analysis_frame(context: dict[str, Any]) -> pd.DataFrame:
    test = context["test"].reset_index(drop=True)
    predictions = context["predictions"].reset_index(drop=True)
    target = context["target"]
    score_column = context["score_column"]
    prediction_column = context["prediction_column"]
    score = predictions[score_column].astype(float) if score_column else pd.Series([np.nan] * len(predictions))
    frame = pd.DataFrame(
        {
            "sample_id": [f"test-{index:06d}" for index in range(len(predictions))],
            "true_label": test[target].astype(int),
            "predicted_label": predictions[prediction_column].astype(int),
            "score": score,
        }
    )
    frame["confidence"] = frame.apply(_confidence, axis=1)
    frame["selected_features"] = _selected_features(test, context["features"])
    frame["explanation_top_features"] = frame["sample_id"].map(lambda sample_id: _explanation_features(context, sample_id))
    return frame


def _high_confidence_errors(frame: pd.DataFrame, threshold: float) -> pd.DataFrame:
    incorrect = frame[frame["true_label"] != frame["predicted_label"]].copy()
    if incorrect.empty:
        return incorrect
    positive_errors = incorrect[(incorrect["predicted_label"] == 1) & (incorrect["score"] >= threshold)]
    negative_errors = incorrect[(incorrect["predicted_label"] == 0) & (incorrect["score"] <= (1 - threshold))]
    return pd.concat([positive_errors, negative_errors]).sort_values("confidence", ascending=False)


def _confidence(row: pd.Series) -> float | None:
    if pd.isna(row["score"]):
        return None
    score = float(row["score"])
    return score if int(row["predicted_label"]) == 1 else 1 - score


def _selected_features(test: pd.DataFrame, features: list[str], limit: int = 8) -> list[dict[str, Any]]:
    selected = [feature for feature in features if feature in test.columns][:limit]
    rows = []
    for _, row in test[selected].iterrows():
        rows.append({feature: row[feature] for feature in selected})
    return rows


def _explanation_features(context: dict[str, Any], sample_id: str) -> list[str]:
    explanation = context["explanations"].get(sample_id)
    if not explanation:
        return []
    return [str(feature.get("feature")) for feature in explanation.get("top_features", [])]
