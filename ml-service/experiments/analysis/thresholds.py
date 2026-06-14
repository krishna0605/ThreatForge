from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score


def threshold_tradeoffs(y_true, y_score, threshold_step: float = 0.05) -> pd.DataFrame:
    if y_score is None:
        return pd.DataFrame(
            columns=[
                "threshold",
                "precision",
                "recall",
                "f1",
                "false_positive_rate",
                "false_negative_rate",
                "predicted_positive_rate",
                "false_positive_count",
                "false_negative_count",
            ]
        )
    y_true = np.asarray(y_true).astype(int)
    y_score = np.asarray(y_score, dtype=float)
    step = max(min(float(threshold_step), 1.0), 0.01)
    thresholds = np.round(np.arange(0.0, 1.0 + step, step), 4)
    rows = []
    for threshold in thresholds:
        y_pred = (y_score >= threshold).astype(int)
        fp = int(((y_true == 0) & (y_pred == 1)).sum())
        fn = int(((y_true == 1) & (y_pred == 0)).sum())
        tn = int(((y_true == 0) & (y_pred == 0)).sum())
        tp = int(((y_true == 1) & (y_pred == 1)).sum())
        rows.append(
            {
                "threshold": float(threshold),
                "precision": float(precision_score(y_true, y_pred, zero_division=0)),
                "recall": float(recall_score(y_true, y_pred, zero_division=0)),
                "f1": float(f1_score(y_true, y_pred, zero_division=0)),
                "false_positive_rate": fp / (fp + tn) if (fp + tn) else None,
                "false_negative_rate": fn / (fn + tp) if (fn + tp) else None,
                "predicted_positive_rate": float(y_pred.mean()) if len(y_pred) else None,
                "false_positive_count": fp,
                "false_negative_count": fn,
            }
        )
    return pd.DataFrame(rows)
