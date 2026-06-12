import pandas as pd

from experiments.models.baseline_factory import build_baseline, build_model, supported_baselines, supported_models


def test_baseline_factory_builds_all_supported_models():
    expected = {
        "majority_classifier",
        "logistic_regression",
        "decision_tree",
        "random_forest",
        "isolation_forest",
        "yara_only_baseline",
        "malware_logistic_regression",
        "malware_random_forest",
        "malware_lightgbm_baseline",
        "malware_xgboost_baseline",
        "lsb_heuristic_baseline",
        "chi_square_heuristic_baseline",
        "histogram_random_forest",
    }

    assert set(supported_baselines()) == expected
    for name in expected:
        model = build_baseline(name, seed=42)
        assert model.name == name


def test_model_factory_exposes_xgboost_as_improved_model():
    assert "xgboost_classifier" in supported_models()
    assert "xgboost_classifier" not in supported_baselines()

    model = build_model("xgboost_classifier", seed=42, params={"n_estimators": 5, "max_depth": 2})

    assert model.name == "xgboost_classifier"
    assert model.model_family == "improved"
    assert model.default_params["n_estimators"] == 5


def test_isolation_forest_prediction_mapping_returns_binary_labels():
    x = pd.DataFrame(
        {
            "duration": [1, 1.2, 0.9, 50, 60, 55],
            "flow_bytes_s": [10, 11, 9, 1000, 1100, 900],
        }
    )
    y = pd.Series([0, 0, 0, 1, 1, 1])
    model = build_baseline("isolation_forest", seed=42)

    model.fit(x, y)
    predictions = model.predict(x)

    assert set(predictions).issubset({0, 1})
    assert len(predictions) == len(x)
