"""Index small Phase 5-9 research artifacts into Supabase."""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..supabase_client import supabase
from .research_service import repo_root, safe_repo_relative


BLOCKED_SUFFIXES = {
    ".parquet",
    ".joblib",
    ".pkl",
    ".npy",
    ".npz",
    ".pcap",
    ".pcapng",
    ".exe",
    ".dll",
    ".bin",
    ".apk",
    ".zip",
    ".tar",
    ".gz",
    ".bz2",
    ".jpg",
    ".jpeg",
    ".png",
    ".pgm",
}
OUTPUT_TABLES = {
    "false_positives.csv": "false_positive",
    "false_negatives.csv": "false_negative",
    "high_confidence_errors.csv": "high_confidence_error",
    "case_studies.csv": "case_study",
}
MAX_OUTPUT_ROWS_PER_FILE = 100


@dataclass
class IndexResult:
    runs_seen: int = 0
    experiments_indexed: int = 0
    models_indexed: int = 0
    outputs_indexed: int = 0
    skipped: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs_seen": self.runs_seen,
            "experiments_indexed": self.experiments_indexed,
            "models_indexed": self.models_indexed,
            "outputs_indexed": self.outputs_indexed,
            "skipped": self.skipped or [],
        }


def index_research_artifacts(runs_dir: str | Path | None = None, user_id: str | None = None) -> IndexResult:
    root = repo_root()
    runs_path = _safe_dir(root, runs_dir or root / "experiments" / "runs")
    result = IndexResult(skipped=[])
    if not runs_path.exists():
        return result

    for run_dir in sorted([path for path in runs_path.iterdir() if path.is_dir()]):
        if run_dir.name.startswith("_"):
            continue
        result.runs_seen += 1
        try:
            metrics = _read_json(_allowed_file(root, run_dir / "metrics.json"))
            run_metadata = _read_json(_allowed_file(root, run_dir / "run_metadata.json"))
            experiment_db_id = _upsert_experiment(run_dir, metrics, run_metadata, user_id)
            result.experiments_indexed += 1
            model_ids = _upsert_models(run_dir, experiment_db_id, metrics, run_metadata)
            result.models_indexed += len(model_ids)
            result.outputs_indexed += _upsert_outputs(run_dir, experiment_db_id, model_ids, metrics)
        except Exception as exc:
            result.skipped.append(f"{run_dir.name}: {exc}")
    return result


def _upsert_experiment(
    run_dir: Path,
    metrics: dict[str, Any],
    run_metadata: dict[str, Any],
    user_id: str | None,
) -> str:
    run_id = run_dir.name
    analysis_dir = run_dir / "analysis"
    analysis_paths = sorted(analysis_dir.glob("*/analysis_summary.json")) if analysis_dir.exists() else []
    limitations = []
    dataset_summary = {}
    for analysis_path in analysis_paths:
        analysis = _read_json(_allowed_file(repo_root(), analysis_path))
        limitations.extend(analysis.get("limitations") or [])
        dataset_summary.update(analysis.get("dataset_warnings") or {})

    payload = {
        "user_id": user_id,
        "experiment_id": metrics.get("experiment_id") or run_metadata.get("experiment_id") or run_id,
        "run_id": run_id,
        "task": metrics.get("task") or run_metadata.get("task"),
        "dataset_id": metrics.get("dataset_id") or run_metadata.get("dataset_id"),
        "model_stage": metrics.get("model_stage") or run_metadata.get("model_stage"),
        "seed": metrics.get("seed") or run_metadata.get("seed"),
        "status": "indexed",
        "config_path": safe_repo_relative(str(run_dir / "config.json")),
        "run_dir": safe_repo_relative(str(run_dir)),
        "metrics_path": safe_repo_relative(str(run_dir / "metrics.json")),
        "analysis_path": _existing_rel(run_dir / "analysis"),
        "explanations_path": _existing_rel(run_dir / "explanations"),
        "processed_metadata_path": safe_repo_relative(
            metrics.get("split_source") or run_metadata.get("processed_metadata_path")
        ),
        "metrics_summary": _compact_metrics(metrics),
        "artifact_paths": _artifact_paths(run_dir),
        "dataset_summary": dataset_summary,
        "limitations": limitations,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    response = supabase.table("research_experiments").upsert(payload, on_conflict="run_id").execute()
    row = (response.data or [{}])[0]
    if row.get("id"):
        return row["id"]
    rows = supabase.table("research_experiments").select("id").eq("run_id", run_id).limit(1).execute().data or []
    if not rows:
        raise RuntimeError(f"Could not resolve research_experiments id for {run_id}")
    return rows[0]["id"]


def _upsert_models(
    run_dir: Path,
    experiment_db_id: str,
    metrics: dict[str, Any],
    run_metadata: dict[str, Any],
) -> dict[str, str]:
    model_ids: dict[str, str] = {}
    for model_name, model_metrics in (metrics.get("models") or {}).items():
        if model_metrics.get("status") != "ok":
            continue
        analysis_path = run_dir / "analysis" / model_name / "analysis_summary.json"
        analysis_summary = _read_json(_allowed_file(repo_root(), analysis_path)) if analysis_path.exists() else {}
        explain_summary_path = run_dir / "explanations" / "explanation_summary.json"
        explain_summary = (
            _read_json(_allowed_file(repo_root(), explain_summary_path)) if explain_summary_path.exists() else {}
        )
        payload = {
            "experiment_id": experiment_db_id,
            "model_name": model_name,
            "model_version": f"{model_name}:{run_dir.name}",
            "task": metrics.get("task") or run_metadata.get("task"),
            "dataset_id": metrics.get("dataset_id") or run_metadata.get("dataset_id"),
            "model_family": model_metrics.get("model_family"),
            "model_stage": model_metrics.get("model_stage") or metrics.get("model_stage"),
            "model_type": model_metrics.get("model_type"),
            "artifact_path": safe_repo_relative(str(run_dir / "models" / f"{model_name}.joblib")),
            "model_card_path": safe_repo_relative(str(run_dir / "model_cards" / f"{model_name}.md")),
            "training_dataset": safe_repo_relative(run_metadata.get("processed_dir")),
            "hyperparameters": model_metrics.get("hyperparameters") or {},
            "metrics_summary": model_metrics,
            "explainability_summary": explain_summary,
            "analysis_summary": analysis_summary,
            "is_active": False,
        }
        response = supabase.table("model_versions").upsert(payload, on_conflict="experiment_id,model_name").execute()
        row = (response.data or [{}])[0]
        model_id = row.get("id")
        if not model_id:
            rows = (
                supabase.table("model_versions")
                .select("id")
                .eq("experiment_id", experiment_db_id)
                .eq("model_name", model_name)
                .limit(1)
                .execute()
                .data
                or []
            )
            model_id = rows[0]["id"] if rows else None
        if model_id:
            model_ids[model_name] = model_id
    return model_ids


def _upsert_outputs(
    run_dir: Path,
    experiment_db_id: str,
    model_ids: dict[str, str],
    metrics: dict[str, Any],
) -> int:
    count = 0
    for output in _explanation_outputs(run_dir, experiment_db_id, model_ids, metrics):
        supabase.table("model_outputs").upsert(output, on_conflict="experiment_id,model_name,sample_id").execute()
        count += 1
    for output in _analysis_outputs(run_dir, experiment_db_id, model_ids, metrics):
        supabase.table("model_outputs").upsert(output, on_conflict="experiment_id,model_name,sample_id").execute()
        count += 1
    return count


def _explanation_outputs(
    run_dir: Path,
    experiment_db_id: str,
    model_ids: dict[str, str],
    metrics: dict[str, Any],
) -> list[dict[str, Any]]:
    samples_dir = run_dir / "explanations" / "samples"
    if not samples_dir.exists():
        return []
    outputs = []
    for path in sorted(samples_dir.glob("*.json"))[: MAX_OUTPUT_ROWS_PER_FILE * 2]:
        payload = _read_json(_allowed_file(repo_root(), path))
        model_name = payload.get("model")
        if model_name not in model_ids:
            continue
        outputs.append(
            {
                "experiment_id": experiment_db_id,
                "model_version_id": model_ids.get(model_name),
                "sample_id": payload.get("sample_id") or path.stem,
                "task": payload.get("task") or metrics.get("task"),
                "dataset_id": payload.get("dataset") or metrics.get("dataset_id"),
                "model_name": model_name,
                "prediction": payload.get("prediction"),
                "prediction_label": payload.get("prediction_label"),
                "confidence": payload.get("confidence"),
                "risk_score": payload.get("risk_score"),
                "top_features": payload.get("top_features") or [],
                "rule_matches": payload.get("rule_matches") or [],
                "explanation": payload,
                "artifact_path": safe_repo_relative(str(path)),
            }
        )
    return outputs


def _analysis_outputs(
    run_dir: Path,
    experiment_db_id: str,
    model_ids: dict[str, str],
    metrics: dict[str, Any],
) -> list[dict[str, Any]]:
    outputs = []
    analysis_dir = run_dir / "analysis"
    if not analysis_dir.exists():
        return outputs
    for model_name, model_id in model_ids.items():
        tables_dir = analysis_dir / model_name / "tables"
        if not tables_dir.exists():
            continue
        for file_name, error_type in OUTPUT_TABLES.items():
            path = tables_dir / file_name
            if not path.exists():
                continue
            for row in _read_csv_rows(_allowed_file(repo_root(), path), MAX_OUTPUT_ROWS_PER_FILE):
                sample_id = row.get("sample_id") or row.get("row_id")
                if sample_id is None:
                    continue
                outputs.append(
                    {
                        "experiment_id": experiment_db_id,
                        "model_version_id": model_id,
                        "sample_id": str(sample_id),
                        "row_id": _int(row.get("row_id")),
                        "task": metrics.get("task"),
                        "dataset_id": metrics.get("dataset_id"),
                        "model_name": model_name,
                        "prediction": _int(row.get("predicted_label") or row.get("prediction")),
                        "prediction_label": row.get("prediction_label"),
                        "true_label": _int(row.get("true_label")),
                        "confidence": _float(row.get("confidence") or row.get("score")),
                        "risk_score": _float(row.get("risk_score") or row.get("score")),
                        "error_type": error_type,
                        "top_features": _json_or_list(row.get("explanation_top_features") or row.get("top_features")),
                        "rule_matches": _json_or_list(row.get("rule_matches")),
                        "explanation": {"source_table": file_name},
                        "artifact_path": safe_repo_relative(str(path)),
                    }
                )
    return outputs


def _safe_dir(root: Path, path: str | Path) -> Path:
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = root / resolved
    resolved = resolved.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"Path is outside repository: {resolved}")
    return resolved


def _allowed_file(root: Path, path: Path) -> Path:
    resolved = _safe_dir(root, path)
    if not resolved.is_file():
        raise FileNotFoundError(resolved)
    if any(part in {"raw", "processed", "interim"} for part in resolved.parts):
        raise ValueError(f"Research indexer refuses dataset artifact path: {resolved}")
    if resolved.suffix.lower() in BLOCKED_SUFFIXES:
        raise ValueError(f"Research indexer refuses large or unsafe artifact type: {resolved}")
    return resolved


def _parse(text: str) -> Any:
    """Read JSON. NaN and Infinity, which Python writes but a database refuses, become None."""
    return json.loads(text, parse_constant=lambda _: None)


def _read_json(path: Path) -> dict[str, Any]:
    return _parse(path.read_text(encoding="utf-8"))


def _read_csv_rows(path: Path, limit: int) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [row for _, row in zip(range(limit), reader)]


def _compact_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "experiment_id": metrics.get("experiment_id"),
        "dataset_id": metrics.get("dataset_id"),
        "task": metrics.get("task"),
        "seed": metrics.get("seed"),
        "model_stage": metrics.get("model_stage"),
        "models": {
            name: {
                key: value
                for key, value in (model_metrics or {}).items()
                if key
                in {
                    "status",
                    "accuracy",
                    "precision",
                    "recall",
                    "f1",
                    "roc_auc",
                    "pr_auc",
                    "false_positive_rate",
                    "false_negative_rate",
                    "latency_ms_per_sample",
                    "model_family",
                    "model_stage",
                    "train_seconds",
                }
            }
            for name, model_metrics in (metrics.get("models") or {}).items()
        },
    }


def _existing_rel(path: Path) -> str | None:
    return safe_repo_relative(str(path)) if path.exists() else None


def _artifact_paths(run_dir: Path) -> dict[str, str | None]:
    return {
        "metrics": safe_repo_relative(str(run_dir / "metrics.json")),
        "run_metadata": safe_repo_relative(str(run_dir / "run_metadata.json")),
        "tables": _existing_rel(run_dir / "tables"),
        "plots": _existing_rel(run_dir / "plots"),
        "explanations": _existing_rel(run_dir / "explanations"),
        "analysis": _existing_rel(run_dir / "analysis"),
    }


def _int(value: Any) -> int | None:
    try:
        if value in (None, ""):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _json_or_list(value: Any) -> list[Any]:
    if not value:
        return []
    if isinstance(value, list):
        return value
    try:
        parsed = _parse(value)
        return parsed if isinstance(parsed, list) else [parsed]
    except (TypeError, ValueError, json.JSONDecodeError):
        return [value]
