from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from data.validation.leakage_checks import row_hashes


def validate_split_frames(train: pd.DataFrame, val: pd.DataFrame, test: pd.DataFrame) -> list[str]:
    errors: list[str] = []
    for name, frame in {"train": train, "val": val, "test": test}.items():
        if frame.empty:
            errors.append(f"{name} split is empty")
        if "target_binary" not in frame.columns:
            errors.append(f"{name} split is missing target_binary")

    hashes = {
        "train": set(row_hashes(train)),
        "val": set(row_hashes(val)),
        "test": set(row_hashes(test)),
    }
    if hashes["train"] & hashes["val"]:
        errors.append("Duplicate rows found across train and val splits")
    if hashes["train"] & hashes["test"]:
        errors.append("Duplicate rows found across train and test splits")
    if hashes["val"] & hashes["test"]:
        errors.append("Duplicate rows found across val and test splits")
    return errors


def validate_processed_dir(processed_dir: Path) -> list[str]:
    errors: list[str] = []
    required = ["train.parquet", "val.parquet", "test.parquet", "metadata.json"]
    for filename in required:
        if not (processed_dir / filename).exists():
            errors.append(f"Missing {filename}")
    if errors:
        return errors

    train = pd.read_parquet(processed_dir / "train.parquet")
    val = pd.read_parquet(processed_dir / "val.parquet")
    test = pd.read_parquet(processed_dir / "test.parquet")
    errors.extend(validate_split_frames(train, val, test))

    metadata = json.loads((processed_dir / "metadata.json").read_text(encoding="utf-8"))
    for key in ("dataset_id", "task", "row_counts", "label_distribution", "features", "targets"):
        if key not in metadata:
            errors.append(f"metadata.json missing {key}")
    return errors

