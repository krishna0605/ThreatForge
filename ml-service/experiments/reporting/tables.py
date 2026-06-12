from __future__ import annotations

from pathlib import Path

import pandas as pd


TABLE_COLUMNS = [
    "model",
    "status",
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
]


def build_baseline_table(metrics_payload: dict) -> pd.DataFrame:
    return build_model_table(metrics_payload)


def build_model_table(metrics_payload: dict) -> pd.DataFrame:
    rows = []
    for model_name, metrics in metrics_payload["models"].items():
        row = {"model": model_name, "status": metrics.get("status", "ok")}
        for column in TABLE_COLUMNS:
            if column not in row:
                row[column] = metrics.get(column)
        rows.append(row)
    return pd.DataFrame(rows, columns=TABLE_COLUMNS)


def write_baseline_table(metrics_payload: dict, output_path: Path) -> pd.DataFrame:
    table = build_model_table(metrics_payload)
    table.to_csv(output_path, index=False)
    return table


def write_model_table(metrics_payload: dict, output_path: Path) -> pd.DataFrame:
    table = build_model_table(metrics_payload)
    table.to_csv(output_path, index=False)
    return table
