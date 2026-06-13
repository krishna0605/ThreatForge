from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns


def write_confusion_matrix_plot(model_name: str, confusion: dict, output_path: Path) -> None:
    matrix = [
        [confusion.get("tn", 0), confusion.get("fp", 0)],
        [confusion.get("fn", 0), confusion.get("tp", 0)],
    ]
    plt.figure(figsize=(4, 3))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Pred Benign", "Pred Attack"],
        yticklabels=["True Benign", "True Attack"],
        cbar=False,
    )
    plt.title(model_name.replace("_", " ").title())
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
