from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import auc, confusion_matrix, precision_recall_curve, roc_curve

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns


def write_analysis_plots(
    output_dir: Path,
    y_true,
    y_pred,
    y_score,
    threshold_table: pd.DataFrame,
    error_tables: dict[str, pd.DataFrame],
    top_features: pd.DataFrame,
) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    _confusion_matrix(y_true, y_pred, output_dir / "confusion_matrix_normalized.png")
    written.append("confusion_matrix_normalized.png")
    if y_score is not None and len(set(np.asarray(y_true).astype(int))) > 1:
        _roc(y_true, y_score, output_dir / "roc_curve.png")
        _pr(y_true, y_score, output_dir / "pr_curve.png")
        _score_distribution(y_true, y_score, output_dir / "score_distribution.png")
        written.extend(["roc_curve.png", "pr_curve.png", "score_distribution.png"])
    if not threshold_table.empty:
        _threshold_tradeoff(threshold_table, output_dir / "threshold_tradeoff.png")
        written.append("threshold_tradeoff.png")
    _error_summary(error_tables, output_dir / "error_analysis_summary.png")
    written.append("error_analysis_summary.png")
    _error_by_confidence(error_tables, output_dir / "error_by_confidence.png")
    written.append("error_by_confidence.png")
    if not top_features.empty:
        _top_features(top_features, output_dir / "top_features.png")
        written.append("top_features.png")
    return written


def _confusion_matrix(y_true, y_pred, output_path: Path) -> None:
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1], normalize="true")
    plt.figure(figsize=(4, 3))
    sns.heatmap(
        matrix,
        annot=True,
        fmt=".2f",
        cmap="Blues",
        xticklabels=["Pred Benign", "Pred Attack"],
        yticklabels=["True Benign", "True Attack"],
        cbar=False,
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _roc(y_true, y_score, output_path: Path) -> None:
    fpr, tpr, _ = roc_curve(y_true, y_score)
    plt.figure(figsize=(4, 3))
    plt.plot(fpr, tpr, label=f"AUC={auc(fpr, tpr):.3f}")
    plt.plot([0, 1], [0, 1], linestyle="--", color="gray")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _pr(y_true, y_score, output_path: Path) -> None:
    precision, recall, _ = precision_recall_curve(y_true, y_score)
    plt.figure(figsize=(4, 3))
    plt.plot(recall, precision, label=f"AUC={auc(recall, precision):.3f}")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _score_distribution(y_true, y_score, output_path: Path) -> None:
    data = pd.DataFrame({"score": y_score, "label": np.asarray(y_true).astype(int)})
    plt.figure(figsize=(5, 3))
    sns.histplot(data=data, x="score", hue="label", bins=20, stat="count", common_norm=False)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _threshold_tradeoff(table: pd.DataFrame, output_path: Path) -> None:
    plt.figure(figsize=(5, 3))
    for column in ("precision", "recall", "f1", "false_positive_rate", "false_negative_rate"):
        if column in table:
            plt.plot(table["threshold"], table[column], label=column)
    plt.xlabel("Threshold")
    plt.ylabel("Metric")
    plt.legend(fontsize="small")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _error_summary(error_tables: dict[str, pd.DataFrame], output_path: Path) -> None:
    counts = {
        "False Positives": len(error_tables.get("false_positives", [])),
        "False Negatives": len(error_tables.get("false_negatives", [])),
        "High Confidence Errors": len(error_tables.get("high_confidence_errors", [])),
    }
    plt.figure(figsize=(5, 3))
    plt.bar(counts.keys(), counts.values(), color=["#d33f49", "#f59f00", "#6f42c1"])
    plt.xticks(rotation=15, ha="right")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _error_by_confidence(error_tables: dict[str, pd.DataFrame], output_path: Path) -> None:
    frames = []
    for name in ("false_positives", "false_negatives"):
        table = error_tables.get(name)
        if table is not None and not table.empty and "confidence" in table:
            frame = table[["confidence"]].copy()
            frame["error_type"] = name
            frames.append(frame)
    plt.figure(figsize=(5, 3))
    if frames:
        data = pd.concat(frames, ignore_index=True)
        sns.histplot(data=data, x="confidence", hue="error_type", bins=10)
    else:
        plt.text(0.5, 0.5, "No errors", ha="center", va="center")
        plt.xlim(0, 1)
        plt.ylim(0, 1)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _top_features(table: pd.DataFrame, output_path: Path) -> None:
    subset = table.head(10).iloc[::-1]
    plt.figure(figsize=(6, 3.5))
    plt.barh(subset["feature"], subset["count"], color="#2b6cb0")
    plt.xlabel("Explanation Count")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
