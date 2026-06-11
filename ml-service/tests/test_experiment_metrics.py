from experiments.metrics import compute_binary_metrics


def test_metrics_compute_binary_classification_values():
    metrics = compute_binary_metrics(
        y_true=[0, 0, 1, 1],
        y_pred=[0, 1, 1, 0],
        y_score=[0.1, 0.8, 0.9, 0.2],
        latency_ms_per_sample=1.25,
    )

    assert metrics["accuracy"] == 0.5
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["f1"] == 0.5
    assert metrics["false_positive_rate"] == 0.5
    assert metrics["false_negative_rate"] == 0.5
    assert metrics["roc_auc"] == 0.75
    assert metrics["pr_auc"] is not None
    assert metrics["latency_ms_per_sample"] == 1.25
    assert metrics["confusion_matrix"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}


def test_auc_metrics_are_null_for_single_class_input():
    metrics = compute_binary_metrics(
        y_true=[0, 0, 0],
        y_pred=[0, 0, 0],
        y_score=[0.1, 0.2, 0.3],
    )

    assert metrics["roc_auc"] is None
    assert metrics["pr_auc"] is None
