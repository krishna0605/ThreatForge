import pandas as pd

from experiments.analysis.errors import error_tables


def _context():
    test = pd.DataFrame(
        {
            "target_binary": [0, 0, 1, 1],
            "duration": [1, 2, 3, 4],
            "target_multiclass": ["benign", "benign", "dos", "probe"],
        }
    )
    predictions = pd.DataFrame(
        {
            "model_prediction": [0, 1, 1, 0],
            "model_score": [0.1, 0.95, 0.85, 0.02],
        }
    )
    return {
        "test": test,
        "predictions": predictions,
        "target": "target_binary",
        "prediction_column": "model_prediction",
        "score_column": "model_score",
        "features": ["duration"],
        "explanations": {},
    }


def test_error_analysis_detects_fp_fn_and_high_confidence_errors():
    tables = error_tables(_context(), top_k_errors=10, high_confidence_threshold=0.9)

    assert len(tables["false_positives"]) == 1
    assert len(tables["false_negatives"]) == 1
    assert len(tables["high_confidence_errors"]) == 2
    assert tables["false_positives"].iloc[0]["confidence"] == 0.95
    assert not tables["class_confusion"].empty
