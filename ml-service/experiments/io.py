from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from experiments.config import ExperimentConfig, resolve_repo_path


SPLIT_FILES = {
    "train": "train.parquet",
    "val": "val.parquet",
    "test": "test.parquet",
}


class ProcessedDatasetMissingError(FileNotFoundError):
    pass


def load_processed_splits(config: ExperimentConfig) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    processed_dir = resolve_repo_path(config, config.processed_dir)
    missing = [name for name in [*SPLIT_FILES.values(), "metadata.json"] if not (processed_dir / name).exists()]
    if missing:
        command = _preprocess_command(config.dataset_id, config.seed)
        raise ProcessedDatasetMissingError(
            f"Processed dataset files are missing in {processed_dir}: {', '.join(missing)}. "
            f"Run Phase 4 preprocessing first: {command}"
        )

    train = pd.read_parquet(processed_dir / SPLIT_FILES["train"])
    val = pd.read_parquet(processed_dir / SPLIT_FILES["val"])
    test = pd.read_parquet(processed_dir / SPLIT_FILES["test"])
    metadata = json.loads((processed_dir / "metadata.json").read_text(encoding="utf-8"))
    return train, val, test, metadata


def infer_feature_columns(config: ExperimentConfig, metadata: dict, frame: pd.DataFrame) -> list[str]:
    metadata_features = metadata.get("features") or []
    features = [feature for feature in metadata_features if feature in frame.columns]
    if not features:
        excluded = {config.target, "target_binary", "target_multiclass", "label"}
        features = [column for column in frame.columns if column not in excluded]
    if not features:
        raise ValueError("Processed dataset has no usable feature columns")
    return features


def split_xy(frame: pd.DataFrame, features: list[str], target: str):
    if target not in frame.columns:
        raise ValueError("Phase 4 preprocessing output is invalid: target_binary is missing")
    converted = frame[features].apply(pd.to_numeric, errors="coerce")
    usable_features = [column for column in converted.columns if converted[column].notna().any()]
    if not usable_features:
        raise ValueError("Processed dataset has no usable feature columns")
    x = converted[usable_features].fillna(0)
    y = frame[target].astype(int)
    return x, y


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _preprocess_command(dataset_id: str, seed: int) -> str:
    return (
        f"cd ml-service && python -m data.cli preprocess --dataset {dataset_id} "
        f"--manifest ../datasets/dataset_manifest.json --seed {seed}"
    )
