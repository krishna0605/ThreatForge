from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.explainability.schemas import TopFeature


def explain_with_lime(
    estimator: Any,
    train_x: pd.DataFrame,
    test_x: pd.DataFrame,
    sample_index: int,
    top_k: int = 5,
) -> list[TopFeature]:
    try:
        from lime.lime_tabular import LimeTabularExplainer
    except ImportError as exc:
        raise ImportError("lime is required for LIME explanations. Install ml-service requirements.") from exc

    if not hasattr(estimator, "predict_proba"):
        raise ValueError("LIME explanations require an estimator with predict_proba")
    explainer = LimeTabularExplainer(
        training_data=train_x.to_numpy(dtype=float),
        feature_names=list(train_x.columns),
        class_names=["benign", "suspicious"],
        mode="classification",
        random_state=42,
        discretize_continuous=False,
    )
    explanation = explainer.explain_instance(
        test_x.iloc[sample_index].to_numpy(dtype=float),
        estimator.predict_proba,
        num_features=top_k,
    )
    weights = _weights_by_feature_name(explanation.as_list(), train_x.columns)
    sample = test_x.iloc[sample_index]
    features: list[TopFeature] = []
    for feature_name, impact in weights[:top_k]:
        direction = "increases_risk" if impact > 0 else "decreases_risk" if impact < 0 else "neutral"
        features.append(
            TopFeature(
                feature=feature_name,
                value=sample[feature_name],
                impact=float(impact),
                direction=direction,
                method="lime",
            )
        )
    return features


def _weights_by_feature_name(raw_weights: list[tuple[str, float]], columns: pd.Index) -> list[tuple[str, float]]:
    mapped: list[tuple[str, float]] = []
    column_names = [str(column) for column in columns]
    for raw_name, weight in raw_weights:
        feature = _match_feature_name(raw_name, column_names)
        if feature is not None:
            mapped.append((feature, float(weight)))
    if mapped:
        return mapped
    return [(name, 0.0) for name in column_names]


def _match_feature_name(raw_name: str, columns: list[str]) -> str | None:
    for name in columns:
        if raw_name == name or raw_name.startswith(f"{name} ") or raw_name.endswith(f" {name}") or name in raw_name:
            return name
    return None
