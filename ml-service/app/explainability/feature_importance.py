from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from app.explainability.schemas import TopFeature


def explain_with_feature_importance(
    estimator: Any,
    train_x: pd.DataFrame,
    test_x: pd.DataFrame,
    sample_index: int,
    y_test: pd.Series | None = None,
    top_k: int = 5,
    method: str = "feature_importance",
) -> list[TopFeature]:
    sample = test_x.iloc[sample_index]
    importances = _model_importance(estimator, train_x.columns)
    if importances is None and y_test is not None and len(set(y_test.astype(int))) > 1:
        importances = _permutation_importance(estimator, test_x, y_test)
        method = "permutation"
    if importances is None:
        importances = pd.Series(np.ones(len(train_x.columns)), index=train_x.columns, dtype=float)
        method = "feature_presence"

    return _top_features_from_series(importances, sample, top_k, method)


def explain_with_coefficients(estimator: Any, sample: pd.Series, top_k: int = 5) -> list[TopFeature]:
    coefficients = getattr(estimator, "coef_", None)
    if coefficients is None:
        return []
    values = np.asarray(coefficients)
    if values.ndim > 1:
        values = values[0]
    impacts = pd.Series(values, index=sample.index)
    return _top_features_from_series(impacts, sample, top_k, "coefficient")


def reconstruction_error_features(
    estimator: Any,
    test_x: pd.DataFrame,
    sample_index: int,
    top_k: int = 5,
) -> list[TopFeature]:
    sample = test_x.iloc[[sample_index]]
    model = getattr(estimator, "model", None)
    if model is None or not hasattr(model, "predict"):
        return explain_with_feature_importance(estimator, test_x, test_x, sample_index, top_k=top_k)
    reconstructed = model.predict(sample)[0]
    errors = np.square(sample.iloc[0].to_numpy(dtype=float) - reconstructed)
    return _top_features_from_series(pd.Series(errors, index=test_x.columns), sample.iloc[0], top_k, "reconstruction_error")


def _model_importance(estimator: Any, columns: pd.Index) -> pd.Series | None:
    if hasattr(estimator, "feature_importances_"):
        return pd.Series(estimator.feature_importances_, index=columns, dtype=float)
    if hasattr(estimator, "coef_"):
        coefficients = np.asarray(estimator.coef_)
        if coefficients.ndim > 1:
            coefficients = coefficients[0]
        return pd.Series(coefficients, index=columns, dtype=float)
    if hasattr(estimator, "model") and hasattr(estimator.model, "feature_importances_"):
        return pd.Series(estimator.model.feature_importances_, index=columns, dtype=float)
    return None


def _permutation_importance(estimator: Any, x: pd.DataFrame, y: pd.Series) -> pd.Series | None:
    try:
        result = permutation_importance(estimator, x, y, n_repeats=5, random_state=42, scoring="f1")
    except Exception:
        return None
    return pd.Series(result.importances_mean, index=x.columns, dtype=float)


def _top_features_from_series(
    impacts: pd.Series,
    sample: pd.Series,
    top_k: int,
    method: str,
) -> list[TopFeature]:
    ordered = impacts.fillna(0).reindex(sample.index).fillna(0)
    ordered = ordered.iloc[np.argsort(np.abs(ordered.to_numpy(dtype=float)))[::-1]][:top_k]
    features: list[TopFeature] = []
    for feature, impact in ordered.items():
        direction = "increases_risk" if impact > 0 else "decreases_risk" if impact < 0 else "neutral"
        features.append(
            TopFeature(
                feature=str(feature),
                value=sample[feature],
                impact=float(impact),
                direction=direction,
                method=method,
            )
        )
    return features
