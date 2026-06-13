from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


class AnalysisArtifactError(FileNotFoundError):
    pass


def load_analysis_context(run_dir: str | Path, model_name: str) -> dict[str, Any]:
    run_path = Path(run_dir).resolve()
    required = ["metrics.json", "run_metadata.json", "predictions_test.parquet"]
    missing = [name for name in required if not (run_path / name).exists()]
    if missing:
        raise AnalysisArtifactError(f"Run directory is missing required analysis files: {', '.join(missing)}")

    metrics = _read_json(run_path / "metrics.json")
    run_metadata = _read_json(run_path / "run_metadata.json")
    config = _read_json(run_path / "config.json") if (run_path / "config.json").exists() else {}
    model_metrics = metrics.get("models", {}).get(model_name)
    if not model_metrics:
        raise ValueError(f"Model {model_name} is not present in metrics.json")
    if model_metrics.get("status") != "ok":
        raise ValueError(f"Model {model_name} did not complete successfully: {model_metrics.get('error', 'unknown error')}")

    predictions = pd.read_parquet(run_path / "predictions_test.parquet")
    prediction_column = f"{model_name}_prediction"
    score_column = f"{model_name}_score"
    if prediction_column not in predictions.columns:
        raise ValueError(f"predictions_test.parquet is missing required column: {prediction_column}")

    processed_dir = Path(run_metadata.get("processed_dir") or config.get("processed_dir", ""))
    if not processed_dir.is_absolute():
        processed_dir = (run_path.parent.parent.parent / processed_dir).resolve()
    test_path = processed_dir / "test.parquet"
    metadata_path = processed_dir / "metadata.json"
    if not test_path.exists():
        raise AnalysisArtifactError(
            f"Processed test split is missing: {test_path}. "
            "Run Phase 4 preprocessing and the matching experiment before analysis."
        )
    test = pd.read_parquet(test_path)
    split_metadata = _read_json(metadata_path) if metadata_path.exists() else {}

    target = config.get("target", "target_binary")
    if target not in test.columns:
        raise ValueError(f"Processed test split is missing target column: {target}")

    explanations = _load_explanations(run_path, model_name)
    features = [feature for feature in metrics.get("features", []) if feature in test.columns]
    if not features:
        features = [
            column
            for column in test.columns
            if column not in {target, "target_binary", "target_multiclass", "label"}
        ]
    return {
        "run_dir": run_path,
        "model_name": model_name,
        "metrics": metrics,
        "model_metrics": model_metrics,
        "run_metadata": run_metadata,
        "config": config,
        "predictions": predictions,
        "prediction_column": prediction_column,
        "score_column": score_column if score_column in predictions.columns else None,
        "test": test,
        "target": target,
        "split_metadata": split_metadata,
        "explanations": explanations,
        "features": features,
    }


def _load_explanations(run_path: Path, model_name: str) -> dict[str, dict[str, Any]]:
    samples_dir = run_path / "explanations" / "samples"
    if not samples_dir.exists():
        return {}
    explanations: dict[str, dict[str, Any]] = {}
    for path in sorted(samples_dir.glob(f"{model_name}_test-*.json")):
        payload = _read_json(path)
        sample_id = payload.get("sample_id")
        if sample_id:
            explanations[str(sample_id)] = payload
    return explanations


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
