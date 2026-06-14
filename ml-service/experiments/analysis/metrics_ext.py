from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_recall_fscore_support,
    precision_score,
    recall_score,
    roc_auc_score,
)


def binary_metrics(y_true, y_pred, y_score=None) -> dict[str, Any]:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "accuracy": _finite(accuracy_score(y_true, y_pred)),
        "precision": _finite(precision_score(y_true, y_pred, zero_division=0)),
        "recall": _finite(recall_score(y_true, y_pred, zero_division=0)),
        "f1": _finite(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": _safe_auc(roc_auc_score, y_true, y_score),
        "pr_auc": _safe_auc(average_precision_score, y_true, y_score),
        "false_positive_rate": _rate(fp, fp + tn),
        "false_negative_rate": _rate(fn, fn + tp),
        "specificity": _rate(tn, tn + fp),
        "negative_predictive_value": _rate(tn, tn + fn),
        "balanced_accuracy": _finite(balanced_accuracy_score(y_true, y_pred)),
        "matthews_correlation_coefficient": _finite(matthews_corrcoef(y_true, y_pred)),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def multiclass_metrics(frame: pd.DataFrame, prediction: pd.Series) -> pd.DataFrame:
    if "target_multiclass" not in frame.columns:
        return pd.DataFrame(columns=["class", "precision", "recall", "f1", "support"])
    y_true = frame["target_multiclass"].astype(str)
    labels = sorted(y_true.unique())
    # Phase 8 has binary predictions unless later phases add multiclass outputs.
    predicted_class = prediction.astype(int).map({0: "benign", 1: "attack"}).astype(str)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        predicted_class,
        labels=labels,
        zero_division=0,
    )
    rows = [
        {
            "class": label,
            "precision": float(precision[index]),
            "recall": float(recall[index]),
            "f1": float(f1[index]),
            "support": int(support[index]),
        }
        for index, label in enumerate(labels)
    ]
    return pd.DataFrame(rows)


def soc_metrics(
    y_true,
    y_pred,
    y_score,
    model_metrics: dict[str, Any],
    explanations_available: bool,
    explanation_count: int,
) -> pd.DataFrame:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    score = np.asarray(y_score, dtype=float) if y_score is not None else None
    predicted_positive = y_pred == 1
    false_positive = (y_true == 0) & (y_pred == 1)
    false_negative = (y_true == 1) & (y_pred == 0)
    high_fp = int(((score >= 0.9) & false_positive).sum()) if score is not None else None
    high_fn = int(((score <= 0.1) & false_negative).sum()) if score is not None else None
    rows = [
        ("alert_volume", int(predicted_positive.sum())),
        ("missed_threat_count", int(false_negative.sum())),
        ("false_alert_count", int(false_positive.sum())),
        ("high_confidence_false_positives", high_fp),
        ("high_confidence_false_negatives", high_fn),
        ("review_burden", _rate(int(predicted_positive.sum()), len(y_pred))),
        ("latency_ms_per_sample", model_metrics.get("latency_ms_per_sample")),
        ("explanations_available", explanations_available),
        ("explanation_count", explanation_count),
    ]
    return pd.DataFrame([{"metric": metric, "value": value} for metric, value in rows])


def dataset_summary(context: dict[str, Any]) -> pd.DataFrame:
    test = context["test"]
    target = context["target"]
    split_metadata = context["split_metadata"]
    rows = [
        ("dataset_id", context["metrics"].get("dataset_id")),
        ("task", context["metrics"].get("task")),
        ("model", context["model_name"]),
        ("test_rows", len(test)),
        ("feature_count", len(context["features"])),
        ("positive_count", int((test[target].astype(int) == 1).sum())),
        ("negative_count", int((test[target].astype(int) == 0).sum())),
        ("leakage_warnings", "; ".join(split_metadata.get("leakage_warnings", []))),
        ("known_limitations", "; ".join(split_metadata.get("known_limitations", []))),
        ("dropped_columns", "; ".join(split_metadata.get("dropped_columns", []))),
    ]
    return pd.DataFrame([{"field": field, "value": value} for field, value in rows])


def model_comparison(metrics_payload: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for model, metrics in metrics_payload.get("models", {}).items():
        row = {"model": model, "status": metrics.get("status")}
        for key in (
            "model_family",
            "model_stage",
            "accuracy",
            "precision",
            "recall",
            "f1",
            "roc_auc",
            "pr_auc",
            "false_positive_rate",
            "false_negative_rate",
            "latency_ms_per_sample",
        ):
            row[key] = metrics.get(key)
        rows.append(row)
    return pd.DataFrame(rows)


def _safe_auc(metric_fn, y_true, y_score):
    if y_score is None or len(set(np.asarray(y_true).astype(int))) < 2:
        return None
    try:
        return _finite(metric_fn(y_true, y_score))
    except ValueError:
        return None


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return _finite(numerator / denominator)


def _finite(value) -> float | None:
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return None
    return value
