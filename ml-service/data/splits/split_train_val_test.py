from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split

from data.schemas import ProcessedDataset


@dataclass
class SplitResult:
    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame
    metadata: dict


def split_dataset(
    dataset: ProcessedDataset,
    seed: int = 42,
    train_size: float = 0.70,
    val_size: float = 0.15,
    test_size: float = 0.15,
) -> SplitResult:
    if round(train_size + val_size + test_size, 6) != 1.0:
        raise ValueError("Split sizes must sum to 1.0")
    if len(dataset.frame) < 3:
        raise ValueError("At least three rows are required to create train/val/test splits")

    frame = dataset.frame.reset_index(drop=True)
    stratify = _stratify_series(frame)

    if "source_image_id" in frame.columns and dataset.task == "steganography_detection":
        train, remainder = _group_split(frame, train_size, seed)
        val_ratio = val_size / (val_size + test_size)
        val, test = _group_split(remainder, val_ratio, seed + 1)
    else:
        train, remainder = train_test_split(
            frame,
            train_size=train_size,
            random_state=seed,
            stratify=stratify,
        )
        remainder_stratify = _stratify_series(remainder)
        val_ratio = val_size / (val_size + test_size)
        val, test = train_test_split(
            remainder,
            train_size=val_ratio,
            random_state=seed,
            stratify=remainder_stratify,
        )

    train = train.reset_index(drop=True)
    val = val.reset_index(drop=True)
    test = test.reset_index(drop=True)

    metadata = {
        "split_strategy": "grouped" if dataset.task == "steganography_detection" and "source_image_id" in frame.columns else "stratified_or_random",
        "split_sizes": {"train": train_size, "val": val_size, "test": test_size},
        "seed": seed,
    }
    return SplitResult(train=train, val=val, test=test, metadata=metadata)


def _stratify_series(frame: pd.DataFrame):
    if "target_binary" not in frame.columns:
        return None
    counts = frame["target_binary"].value_counts()
    if len(counts) < 2 or counts.min() < 2:
        return None
    return frame["target_binary"]


def _group_split(frame: pd.DataFrame, train_size: float, seed: int):
    splitter = GroupShuffleSplit(n_splits=1, train_size=train_size, random_state=seed)
    train_idx, other_idx = next(splitter.split(frame, groups=frame["source_image_id"]))
    return frame.iloc[train_idx], frame.iloc[other_idx]

