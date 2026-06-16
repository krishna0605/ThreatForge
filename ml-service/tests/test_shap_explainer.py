import importlib.util

import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

from app.explainability.shap_explainer import explain_with_shap, supports_shap


@pytest.mark.skipif(importlib.util.find_spec("shap") is None, reason="shap is not installed")
def test_shap_explainer_returns_top_features_for_tree_model():
    x = pd.DataFrame(
        {
            "duration": [1, 2, 3, 50, 60, 70],
            "bytes": [10, 11, 12, 900, 950, 990],
            "packets": [1, 2, 2, 40, 45, 50],
        }
    )
    y = pd.Series([0, 0, 0, 1, 1, 1])
    model = RandomForestClassifier(n_estimators=10, random_state=42).fit(x, y)

    features = explain_with_shap(model, x, x, sample_index=0, top_k=2)

    assert supports_shap(model, "random_forest")
    assert len(features) == 2
    assert all(feature.method == "shap" for feature in features)
    assert all(feature.feature in x.columns for feature in features)
