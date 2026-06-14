from experiments.analysis.thresholds import threshold_tradeoffs


def test_threshold_tradeoffs_include_fpr_fnr_and_counts():
    table = threshold_tradeoffs(
        y_true=[0, 0, 1, 1],
        y_score=[0.1, 0.7, 0.8, 0.4],
        threshold_step=0.5,
    )

    assert set(["threshold", "precision", "recall", "f1", "false_positive_rate", "false_negative_rate"]).issubset(table.columns)
    assert table.iloc[0]["threshold"] == 0.0
    assert table.iloc[-1]["threshold"] == 1.0
    at_half = table[table["threshold"] == 0.5].iloc[0]
    assert at_half["false_positive_count"] == 1
    assert at_half["false_negative_count"] == 1


def test_threshold_tradeoffs_returns_empty_shape_without_scores():
    table = threshold_tradeoffs(y_true=[0, 1], y_score=None)

    assert table.empty
    assert "false_negative_count" in table.columns
