import pandas as pd

from experiments.analysis.plots import write_analysis_plots
from experiments.analysis.thresholds import threshold_tradeoffs


def test_analysis_plots_write_expected_figures(tmp_path):
    y_true = [0, 0, 1, 1]
    y_pred = [0, 1, 1, 0]
    y_score = [0.1, 0.8, 0.9, 0.2]
    threshold_table = threshold_tradeoffs(y_true, y_score, 0.5)
    error_tables = {
        "false_positives": pd.DataFrame({"confidence": [0.8]}),
        "false_negatives": pd.DataFrame({"confidence": [0.8]}),
        "high_confidence_errors": pd.DataFrame({"confidence": [0.8]}),
    }
    top_features = pd.DataFrame({"feature": ["duration"], "count": [2], "mean_abs_impact": [0.3]})

    written = write_analysis_plots(tmp_path, y_true, y_pred, y_score, threshold_table, error_tables, top_features)

    assert "roc_curve.png" in written
    assert "pr_curve.png" in written
    assert "confusion_matrix_normalized.png" in written
    assert (tmp_path / "threshold_tradeoff.png").exists()
    assert (tmp_path / "top_features.png").exists()
