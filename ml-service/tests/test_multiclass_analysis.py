import pandas as pd

from experiments.analysis.metrics_ext import multiclass_metrics


def test_multiclass_metrics_are_created_when_target_multiclass_exists():
    frame = pd.DataFrame({"target_multiclass": ["benign", "benign", "attack", "attack"]})
    prediction = pd.Series([0, 1, 1, 1])

    table = multiclass_metrics(frame, prediction)

    assert set(table["class"]) == {"attack", "benign"}
    assert "support" in table.columns


def test_multiclass_metrics_skip_cleanly_without_target_multiclass():
    frame = pd.DataFrame({"target_binary": [0, 1]})
    table = multiclass_metrics(frame, pd.Series([0, 1]))

    assert table.empty
    assert "class" in table.columns
