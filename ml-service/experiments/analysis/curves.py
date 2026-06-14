from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve


def roc_curve_table(y_true, y_score) -> pd.DataFrame:
    if y_score is None or len(set(np.asarray(y_true).astype(int))) < 2:
        return pd.DataFrame(columns=["threshold", "false_positive_rate", "true_positive_rate"])
    fpr, tpr, thresholds = roc_curve(y_true, y_score)
    return pd.DataFrame(
        {
            "threshold": thresholds,
            "false_positive_rate": fpr,
            "true_positive_rate": tpr,
        }
    )


def pr_curve_table(y_true, y_score) -> pd.DataFrame:
    if y_score is None or len(set(np.asarray(y_true).astype(int))) < 2:
        return pd.DataFrame(columns=["threshold", "precision", "recall"])
    precision, recall, thresholds = precision_recall_curve(y_true, y_score)
    threshold_values = list(thresholds) + [float("nan")]
    return pd.DataFrame(
        {
            "threshold": threshold_values,
            "precision": precision,
            "recall": recall,
        }
    )
