import pandas as pd

from experiments.analysis.case_studies import select_case_studies


def test_case_studies_select_error_and_borderline_examples_with_explanations():
    context = {
        "test": pd.DataFrame(
            {
                "target_binary": [1, 0, 1, 0],
                "duration": [10, 20, 30, 40],
            }
        ),
        "predictions": pd.DataFrame(
            {
                "model_prediction": [1, 1, 0, 0],
                "model_score": [0.95, 0.91, 0.08, 0.49],
            }
        ),
        "target": "target_binary",
        "prediction_column": "model_prediction",
        "score_column": "model_score",
        "features": ["duration"],
        "explanations": {
            "test-000001": {
                "top_features": [{"feature": "duration"}],
            }
        },
    }

    table = select_case_studies(context, top_k=2)

    assert {"highest_confidence_true_positive", "highest_confidence_false_positive", "highest_confidence_false_negative", "borderline_near_threshold"}.issubset(set(table["group"]))
    fp = table[table["sample_id"] == "test-000001"].iloc[0]
    assert fp["explanation_available"] is True
    assert fp["explanation_top_features"] == ["duration"]
