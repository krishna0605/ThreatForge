from experiments.analysis.metrics_ext import binary_metrics


def test_extended_binary_metrics_include_soc_relevant_rates():
    metrics = binary_metrics(
        y_true=[0, 0, 1, 1],
        y_pred=[0, 1, 1, 0],
        y_score=[0.1, 0.8, 0.9, 0.2],
    )

    assert metrics["specificity"] == 0.5
    assert metrics["negative_predictive_value"] == 0.5
    assert metrics["balanced_accuracy"] == 0.5
    assert metrics["matthews_correlation_coefficient"] == 0.0
    assert metrics["tn"] == 1
    assert metrics["fp"] == 1
    assert metrics["fn"] == 1
    assert metrics["tp"] == 1


def test_extended_binary_metrics_handle_single_class_auc_safely():
    metrics = binary_metrics(
        y_true=[0, 0, 0],
        y_pred=[0, 0, 0],
        y_score=[0.1, 0.2, 0.3],
    )

    assert metrics["roc_auc"] is None
    assert metrics["pr_auc"] is None
