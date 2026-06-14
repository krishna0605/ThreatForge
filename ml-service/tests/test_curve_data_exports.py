import pandas as pd

from experiments.analysis.curves import pr_curve_table, roc_curve_table


def test_curve_tables_are_generated_when_scores_exist():
    roc = roc_curve_table([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    pr = pr_curve_table([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])

    assert list(roc.columns) == ["threshold", "false_positive_rate", "true_positive_rate"]
    assert list(pr.columns) == ["threshold", "precision", "recall"]
    assert not roc.empty
    assert not pr.empty


def test_curve_tables_are_empty_without_scores():
    roc = roc_curve_table([0, 1], None)
    pr = pr_curve_table([0, 1], None)

    assert roc.empty
    assert pr.empty
    assert "threshold" in roc.columns
    assert "threshold" in pr.columns
