from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from experiments.analysis.errors import _analysis_frame


def select_case_studies(context: dict[str, Any], top_k: int = 10) -> pd.DataFrame:
    frame = _analysis_frame(context)
    groups = [
        _group(frame, "highest_confidence_true_positive", (frame.true_label == 1) & (frame.predicted_label == 1), top_k),
        _group(frame, "highest_confidence_false_positive", (frame.true_label == 0) & (frame.predicted_label == 1), top_k),
        _group(frame, "highest_confidence_false_negative", (frame.true_label == 1) & (frame.predicted_label == 0), top_k),
        _borderline(frame, top_k),
    ]
    result = pd.concat([group for group in groups if not group.empty], ignore_index=True)
    if result.empty:
        return _empty()
    result["explanation_available"] = result["explanation_top_features"].apply(lambda value: True if value else False).astype(object)
    result["analyst_interpretation"] = result.apply(_interpretation, axis=1)
    result["limitation"] = "Case studies are examples for review and are not proof of malicious activity."
    return result[
        [
            "sample_id",
            "group",
            "true_label",
            "predicted_label",
            "score",
            "confidence",
            "selected_features",
            "explanation_available",
            "explanation_top_features",
            "analyst_interpretation",
            "limitation",
        ]
    ]


def _group(frame: pd.DataFrame, name: str, mask, top_k: int) -> pd.DataFrame:
    rows = frame[mask].copy()
    if rows.empty:
        return rows
    rows["group"] = name
    return rows.sort_values("confidence", ascending=False).head(top_k)


def _borderline(frame: pd.DataFrame, top_k: int) -> pd.DataFrame:
    rows = frame.dropna(subset=["score"]).copy()
    if rows.empty:
        return rows
    rows["distance_to_0_5"] = (rows["score"].astype(float) - 0.5).abs()
    rows["group"] = "borderline_near_threshold"
    return rows.sort_values("distance_to_0_5", ascending=True).head(top_k)


def _interpretation(row: pd.Series) -> str:
    if row["true_label"] == row["predicted_label"]:
        return "Correct prediction selected for comparison against error cases."
    if row["predicted_label"] == 1:
        return "False positive selected to inspect which evidence may increase analyst review burden."
    return "False negative selected to inspect missed-threat behavior and possible weak feature signals."


def _empty() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "sample_id",
            "group",
            "true_label",
            "predicted_label",
            "score",
            "confidence",
            "selected_features",
            "explanation_available",
            "explanation_top_features",
            "analyst_interpretation",
            "limitation",
        ]
    )
