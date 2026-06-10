from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from data.loaders import load_cicids2017, load_ember, load_stego, load_unsw_nb15
from data.preprocessors import malware_preprocessor, network_preprocessor, stego_preprocessor
from data.registry import get_dataset, load_manifest, resolve_repo_path
from data.schemas import LoadedDataset, ProcessedDataset
from data.splits.split_train_val_test import split_dataset
from data.splits.validate_splits import validate_processed_dir, validate_split_frames
from data.validation.manifest_validator import validate_manifest as validate_manifest_file


LoaderFn = Callable[..., LoadedDataset]
PreprocessorFn = Callable[[LoadedDataset], ProcessedDataset]

LOADERS: dict[str, LoaderFn] = {
    "cicids2017": load_cicids2017.load,
    "unsw_nb15": load_unsw_nb15.load,
    "ember": load_ember.load,
    "alaska2": load_stego.load,
    "bossbase": load_stego.load,
    "generated_lsb_stego": load_stego.load,
}

PREPROCESSORS: dict[str, PreprocessorFn] = {
    "network_anomaly_detection": network_preprocessor.preprocess,
    "malware_feature_classification": malware_preprocessor.preprocess,
    "steganography_detection": stego_preprocessor.preprocess,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ThreatForge research data pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate-manifest")
    validate_parser.add_argument("--manifest", required=True)

    inspect_parser = subparsers.add_parser("inspect")
    inspect_parser.add_argument("--dataset", required=True)
    inspect_parser.add_argument("--manifest", required=True)

    preprocess_parser = subparsers.add_parser("preprocess")
    preprocess_parser.add_argument("--dataset", required=True)
    preprocess_parser.add_argument("--manifest", required=True)
    preprocess_parser.add_argument("--seed", type=int, default=42)

    validate_splits_parser = subparsers.add_parser("validate-splits")
    validate_splits_parser.add_argument("--dataset", required=True)
    validate_splits_parser.add_argument("--manifest", required=True)

    args = parser.parse_args(argv)

    try:
        if args.command == "validate-manifest":
            return _cmd_validate_manifest(args.manifest)
        if args.command == "inspect":
            return _cmd_inspect(args.manifest, args.dataset)
        if args.command == "preprocess":
            return _cmd_preprocess(args.manifest, args.dataset, args.seed)
        if args.command == "validate-splits":
            return _cmd_validate_splits(args.manifest, args.dataset)
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    return 1


def _cmd_validate_manifest(manifest_path: str) -> int:
    errors = validate_manifest_file(manifest_path)
    if errors:
        print("Manifest validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Manifest validation passed")
    return 0


def _cmd_inspect(manifest_path: str, dataset_id: str) -> int:
    manifest = load_manifest(manifest_path)
    record = get_dataset(manifest, dataset_id)
    raw_path = resolve_repo_path(manifest, record.raw_path)
    processed_path = resolve_repo_path(manifest, record.processed_path)
    raw_files = [path for path in raw_path.rglob("*") if path.is_file()] if raw_path.exists() else []
    raw_files = [path for path in raw_files if path.name != ".gitkeep"]

    print(f"Dataset: {record.dataset_id} ({record.name})")
    print(f"Task: {record.task}")
    print(f"Status: {record.status}")
    print(f"Raw path: {raw_path}")
    print(f"Processed path: {processed_path}")
    print(f"Raw files found: {len(raw_files)}")
    if not raw_files:
        print("No local raw files found. Download the dataset manually into the configured raw path before preprocessing.")
    return 0


def _cmd_preprocess(manifest_path: str, dataset_id: str, seed: int) -> int:
    manifest = load_manifest(manifest_path)
    record = get_dataset(manifest, dataset_id)
    loader = LOADERS.get(record.dataset_id)
    preprocessor = PREPROCESSORS.get(record.task)
    if loader is None:
        raise ValueError(f"No loader registered for {record.dataset_id}")
    if preprocessor is None:
        raise ValueError(f"No preprocessor registered for task {record.task}")

    loaded = loader(manifest, record)
    processed = preprocessor(loaded)
    split_result = split_dataset(processed, seed=seed)
    split_errors = validate_split_frames(split_result.train, split_result.val, split_result.test)
    if split_errors:
        raise ValueError(f"Split validation failed: {split_errors}")

    processed_dir = resolve_repo_path(manifest, record.processed_path)
    processed_dir.mkdir(parents=True, exist_ok=True)
    split_result.train.to_parquet(processed_dir / "train.parquet", index=False)
    split_result.val.to_parquet(processed_dir / "val.parquet", index=False)
    split_result.test.to_parquet(processed_dir / "test.parquet", index=False)

    metadata = _build_metadata(loaded, processed, split_result, seed)
    (processed_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Processed dataset written to {processed_dir}")
    return 0


def _cmd_validate_splits(manifest_path: str, dataset_id: str) -> int:
    manifest = load_manifest(manifest_path)
    record = get_dataset(manifest, dataset_id)
    processed_dir = resolve_repo_path(manifest, record.processed_path)
    errors = validate_processed_dir(processed_dir)
    if errors:
        print("Split validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Split validation passed")
    return 0


def _build_metadata(loaded, processed, split_result, seed: int) -> dict:
    label_distribution = {
        "train": _distribution(split_result.train),
        "val": _distribution(split_result.val),
        "test": _distribution(split_result.test),
    }
    return {
        "dataset_id": processed.dataset_id,
        "task": processed.task,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "source_files": loaded.source_files,
        "row_counts": {
            "raw": int(processed.metadata.get("raw_rows", len(loaded.frame))),
            "after_cleaning": int(len(processed.frame)),
            "train": int(len(split_result.train)),
            "val": int(len(split_result.val)),
            "test": int(len(split_result.test)),
        },
        "label_distribution": label_distribution,
        "features": processed.features,
        "targets": processed.targets,
        "categorical_mappings": processed.metadata.get("categorical_mappings", {}),
        "dropped_columns": processed.metadata.get("dropped_columns", []),
        "leakage_warnings": processed.metadata.get("leakage_warnings", []),
        "preprocessing_steps": processed.metadata.get("preprocessing_steps", []),
        "known_limitations": processed.metadata.get("known_limitations", []),
        "split": split_result.metadata,
    }


def _distribution(frame: pd.DataFrame) -> dict[str, int]:
    if "target_binary" not in frame.columns:
        return {}
    return {str(key): int(value) for key, value in frame["target_binary"].value_counts().sort_index().items()}


if __name__ == "__main__":
    raise SystemExit(main())

