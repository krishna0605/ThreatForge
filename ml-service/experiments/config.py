from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SUPPORTED_METRICS = {
    "accuracy",
    "precision",
    "recall",
    "f1",
    "roc_auc",
    "pr_auc",
    "false_positive_rate",
    "false_negative_rate",
    "latency_ms_per_sample",
}


@dataclass(frozen=True)
class ExperimentConfig:
    experiment_id: str
    dataset_id: str
    task: str
    processed_dir: str
    output_dir: str
    seed: int
    target: str
    models: list[str]
    metrics: list[str]
    model_stage: str
    params: dict[str, dict[str, Any]]
    config_path: Path
    repo_root: Path


def load_experiment_config(config_path: str | Path) -> ExperimentConfig:
    path = Path(config_path).resolve()
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_config_payload(payload)
    if errors:
        raise ValueError("Invalid experiment config: " + "; ".join(errors))
    return ExperimentConfig(
        experiment_id=payload["experiment_id"],
        dataset_id=payload["dataset_id"],
        task=payload["task"],
        processed_dir=payload["processed_dir"],
        output_dir=payload["output_dir"],
        seed=int(payload.get("seed", 42)),
        target=payload["target"],
        models=list(payload["models"]),
        metrics=list(payload["metrics"]),
        model_stage=payload.get("model_stage", "phase_5_baseline"),
        params=payload.get("params", {}),
        config_path=path,
        repo_root=find_repo_root(path),
    )


def validate_config_payload(payload: dict[str, Any]) -> list[str]:
    required = [
        "experiment_id",
        "dataset_id",
        "task",
        "processed_dir",
        "output_dir",
        "target",
        "models",
        "metrics",
    ]
    errors = [f"missing required field: {field}" for field in required if field not in payload]
    if "models" in payload and not payload["models"]:
        errors.append("models must contain at least one model")
    if "target" in payload and not str(payload["target"]).strip():
        errors.append("target must not be empty")
    if "params" in payload and not isinstance(payload["params"], dict):
        errors.append("params must be an object keyed by model name")
    if "model_stage" in payload and not str(payload["model_stage"]).strip():
        errors.append("model_stage must not be empty")
    unknown_metrics = sorted(set(payload.get("metrics", [])) - SUPPORTED_METRICS)
    if unknown_metrics:
        errors.append(f"unsupported metrics: {', '.join(unknown_metrics)}")
    return errors


def find_repo_root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists():
            return candidate
    # Tests often create temp configs outside a Git repo.
    return start.parent


def resolve_repo_path(config: ExperimentConfig, value: str | Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return (config.repo_root / path).resolve()
