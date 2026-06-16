import importlib.util

import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from app.explainability.lime_explainer import explain_with_lime


@pytest.mark.skipif(importlib.util.find_spec("lime") is None, reason="lime is not installed")
def test_lime_explainer_returns_local_features():
    x = pd.DataFrame(
        {
            "entropy": [1, 2, 3, 7, 8, 9],
            "imports": [0, 1, 1, 8, 9, 10],
            "sections": [2, 2, 3, 7, 8, 9],
        }
    )
    y = pd.Series([0, 0, 0, 1, 1, 1])
    model = LogisticRegression().fit(x, y)

    features = explain_with_lime(model, x, x, sample_index=0, top_k=2)

    assert len(features) == 2
    assert all(feature.method == "lime" for feature in features)
    assert all(feature.feature in x.columns for feature in features)
