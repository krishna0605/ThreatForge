from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.explainability.schemas import TopFeature


TREE_MODEL_HINTS = (
    "xgb",
    "lgbm",
    "randomforest",
    "decisiontree",
    "gradientboosting",
)


def supports_shap(estimator: Any, model_name: str) -> bool:
    name = f"{model_name} {estimator.__class__.__name__}".lower()
    return any(hint in name for hint in TREE_MODEL_HINTS) or hasattr(estimator, "feature_importances_")


def explain_with_shap(
    estimator: Any,
    background_x: pd.DataFrame,
    test_x: pd.DataFrame,
    sample_index: int,
    top_k: int = 5,
) -> list[TopFeature]:
    try:
        import shap
    except ImportError as exc:
        raise ImportError("shap is required for SHAP explanations. Install ml-service requirements.") from exc

    background = background_x.sample(min(len(background_x), 100), random_state=42) if len(background_x) > 100 else background_x
    sample = test_x.iloc[[sample_index]]
    explainer = shap.TreeExplainer(estimator, data=background, feature_perturbation="interventional")
    values = explainer.shap_values(sample)
    attribution = _positive_class_values(values)
    return _to_top_features(attribution, sample.iloc[0], top_k)


def _positive_class_values(values: Any) -> np.ndarray:
    if isinstance(values, list):
        selected = values[1] if len(values) > 1 else values[0]
    else:
        selected = values
    array = np.asarray(selected)
    if array.ndim == 3:
        array = array[:, :, 1] if array.shape[-1] > 1 else array[:, :, 0]
    if array.ndim == 2:
        array = array[0]
    return array.astype(float)


def _to_top_features(values: np.ndarray, sample: pd.Series, top_k: int) -> list[TopFeature]:
    order = np.argsort(np.abs(values))[::-1][:top_k]
    features: list[TopFeature] = []
    for index in order:
        impact = float(values[index])
        direction = "increases_risk" if impact > 0 else "decreases_risk" if impact < 0 else "neutral"
        feature = str(sample.index[index])
        features.append(
            TopFeature(
                feature=feature,
                value=sample.iloc[index],
                impact=impact,
                direction=direction,
                method="shap",
            )
        )
    return features
