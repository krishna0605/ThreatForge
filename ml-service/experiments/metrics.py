from __future__ import annotations

import math

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def compute_binary_metrics(
    y_true,
    y_pred,
    y_score=None,
    latency_ms_per_sample: float | None = None,
) -> dict:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    roc_auc = _safe_auc(roc_auc_score, y_true, y_score)
    pr_auc = _safe_auc(average_precision_score, y_true, y_score)
    return {
        "accuracy": _finite_float(accuracy_score(y_true, y_pred)),
        "precision": _finite_float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": _finite_float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": _finite_float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "false_positive_rate": _rate(fp, fp + tn),
        "false_negative_rate": _rate(fn, fn + tp),
        "latency_ms_per_sample": _finite_float(latency_ms_per_sample or 0.0),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
    }


def _safe_auc(metric_fn, y_true, y_score):
    if y_score is None or len(set(y_true)) < 2:
        return None
    try:
        return _finite_float(metric_fn(y_true, y_score))
    except ValueError:
        return None


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return _finite_float(numerator / denominator)


def _finite_float(value) -> float | None:
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return None
    return value
