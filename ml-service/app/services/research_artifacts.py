"""Safe readers for local research experiment artifacts."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.services.model_registry import ModelRegistry


class ResearchArtifactError(Exception):
    """Expected research artifact validation failure."""

    def __init__(self, code: str, message: str, status_code: int = 400, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class ResearchArtifactService:
    """Read small research summaries without exposing raw/generated artifacts."""

    def __init__(self, repo_root: str | Path | None = None):
        self.repo_root = self._resolve_repo_root(repo_root)
        self.experiments_dir = self.repo_root / "experiments"
        self.metrics_dir = self.experiments_dir / "metrics"
        self.runs_dir = self.experiments_dir / "runs"

    def list_metric_rows(
        self,
        dataset_id: str | None = None,
        task: str | None = None,
        model: str | None = None,
        stage: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        seen_runs: set[str] = set()
        for metrics_path in self._metric_files():
            run_id = metrics_path.parent.name
            if run_id in seen_runs or run_id == "_resolved_configs":
                continue
            seen_runs.add(run_id)
            payload = self._read_json(metrics_path)
            rows.extend(self._rows_from_metrics(metrics_path, payload))

        filtered = [
            row for row in rows
            if self._matches(row, dataset_id=dataset_id, task=task, model=model, stage=stage)
        ]
        filtered.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
        return filtered[:limit]

    def list_models(self, source: str = "all", task: str | None = None, active_only: bool = False) -> dict[str, Any]:
        if source not in {"all", "runtime", "research"}:
            raise ResearchArtifactError(
                "invalid_research_filter",
                "source must be one of: all, runtime, research.",
                400,
                {"source": source},
            )

        runtime_models = []
        if source in {"all", "runtime"}:
            manifest = ModelRegistry.get_manifest()
            for model_name, info in manifest.get("models", {}).items():
                if active_only and not info.get("active", False):
                    continue
                inferred_task = self._infer_task(model_name, info)
                if task and inferred_task != task:
                    continue
                runtime_models.append({
                    "model_name": model_name,
                    "active": bool(info.get("active", False)),
                    "model_type": "runtime_inference",
                    "version": info.get("version"),
                    "task": inferred_task,
                    "algorithm": info.get("algorithm"),
                    "metadata": {
                        "features": info.get("features", []),
                        "metrics": info.get("metrics", {}),
                        "description": info.get("description"),
                    },
                })

        research_models = []
        if source in {"all", "research"}:
            for row in self.list_metric_rows(task=task, limit=1000):
                if active_only and row.get("status") != "ok":
                    continue
                research_models.append({
                    "model_name": row["model_name"],
                    "run_id": row["run_id"],
                    "dataset_id": row.get("dataset_id"),
                    "task": row.get("task"),
                    "model_family": row.get("model_family"),
                    "model_stage": row.get("model_stage"),
                    "status": row.get("status"),
                    "metrics_summary": {
                        "accuracy": row.get("accuracy"),
                        "f1": row.get("f1"),
                        "roc_auc": row.get("roc_auc"),
                    },
                })

        return {
            "runtime_models": runtime_models,
            "research_models": research_models,
            "artifact_status": {
                "runtime_registry_available": True,
                "research_artifacts_available": bool(research_models),
            },
        }

    def resolve_run_dir(self, run_dir: str) -> Path:
        if not run_dir:
            raise ResearchArtifactError("missing_research_artifact", "run_dir is required.", 400)

        requested = Path(run_dir)
        if not requested.is_absolute():
            requested = self.repo_root / requested
        resolved = requested.resolve()

        if not self._is_relative_to(resolved, self.repo_root):
            raise ResearchArtifactError("unsafe_research_path", "run_dir must resolve under the repository root.", 400)
        if not self._is_relative_to(resolved, self.runs_dir.resolve()):
            raise ResearchArtifactError("unsafe_research_path", "run_dir must resolve under experiments/runs.", 400)
        if "_resolved_configs" in resolved.parts:
            raise ResearchArtifactError("unsafe_research_path", "_resolved_configs is not an explainable run directory.", 400)
        if not resolved.exists() or not resolved.is_dir():
            raise ResearchArtifactError("research_run_not_found", "The requested experiment run directory was not found.", 404)

        required = ["config.json", "metrics.json", "run_metadata.json", "predictions_test.parquet"]
        missing = [name for name in required if not (resolved / name).exists()]
        if missing:
            raise ResearchArtifactError(
                "missing_research_artifact",
                "Run directory is missing required artifacts.",
                400,
                {"missing": missing},
            )
        return resolved

    def validate_model_in_run(self, run_dir: Path, model_name: str) -> None:
        if not model_name:
            raise ResearchArtifactError("research_model_not_found", "model is required.", 400)
        payload = self._read_json(run_dir / "metrics.json")
        model_metrics = payload.get("models", {}).get(model_name)
        if not model_metrics:
            raise ResearchArtifactError("research_model_not_found", f"Model {model_name} is not present in metrics.json.", 404)
        if model_metrics.get("status") != "ok":
            raise ResearchArtifactError(
                "research_model_not_found",
                f"Model {model_name} did not complete successfully.",
                400,
                {"status": model_metrics.get("status"), "error": model_metrics.get("error")},
            )

    def relative_path(self, path: str | Path) -> str:
        resolved = Path(path).resolve()
        if not self._is_relative_to(resolved, self.repo_root):
            raise ResearchArtifactError("unsafe_research_path", "Path must resolve under the repository root.", 400)
        return resolved.relative_to(self.repo_root).as_posix()

    def _metric_files(self) -> list[Path]:
        files: list[Path] = []
        if self.metrics_dir.exists():
            files.extend(sorted(self.metrics_dir.glob("*/metrics.json")))
        if self.runs_dir.exists():
            files.extend(sorted(self.runs_dir.glob("*/metrics.json")))
        return [path for path in files if "_resolved_configs" not in path.parts]

    def _rows_from_metrics(self, metrics_path: Path, payload: dict[str, Any]) -> list[dict[str, Any]]:
        run_id = metrics_path.parent.name
        rows = []
        for model_name, model_metrics in payload.get("models", {}).items():
            rows.append({
                "run_id": run_id,
                "experiment_id": payload.get("experiment_id"),
                "dataset_id": payload.get("dataset_id"),
                "task": payload.get("task"),
                "model_name": model_name,
                "model_family": model_metrics.get("model_family"),
                "model_stage": model_metrics.get("model_stage"),
                "status": model_metrics.get("status"),
                "accuracy": model_metrics.get("accuracy"),
                "precision": model_metrics.get("precision"),
                "recall": model_metrics.get("recall"),
                "f1": model_metrics.get("f1"),
                "roc_auc": model_metrics.get("roc_auc"),
                "pr_auc": model_metrics.get("pr_auc"),
                "false_positive_rate": model_metrics.get("false_positive_rate"),
                "false_negative_rate": model_metrics.get("false_negative_rate"),
                "latency_ms_per_sample": model_metrics.get("latency_ms_per_sample"),
                "created_at": payload.get("created_at"),
                "metrics_path": self._safe_relative_or_none(metrics_path),
            })
        return rows

    def _matches(
        self,
        row: dict[str, Any],
        dataset_id: str | None,
        task: str | None,
        model: str | None,
        stage: str | None,
    ) -> bool:
        return (
            (not dataset_id or row.get("dataset_id") == dataset_id)
            and (not task or row.get("task") == task)
            and (not model or row.get("model_name") == model)
            and (not stage or row.get("model_stage") == stage)
        )

    def _safe_relative_or_none(self, path: Path) -> str | None:
        try:
            return self.relative_path(path)
        except ResearchArtifactError:
            return None

    def _read_json(self, path: Path) -> dict[str, Any]:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ResearchArtifactError("missing_research_artifact", f"Missing artifact: {path.name}", 404)
        except json.JSONDecodeError as exc:
            raise ResearchArtifactError("missing_research_artifact", f"Invalid JSON artifact: {path.name}", 400, {"error": str(exc)})

    def _resolve_repo_root(self, repo_root: str | Path | None) -> Path:
        if repo_root:
            return Path(repo_root).resolve()
        env_root = os.environ.get("THREATFORGE_REPO_ROOT")
        if env_root:
            return Path(env_root).resolve()
        return Path(__file__).resolve().parents[3]

    def _infer_task(self, model_name: str, info: dict[str, Any]) -> str:
        text = " ".join([
            model_name,
            str(info.get("description", "")),
            " ".join(info.get("features", [])),
        ]).lower()
        if "stego" in text or "lsb" in text:
            return "steganography_detection"
        if "network" in text or "packet" in text or "flow" in text:
            return "network_anomaly_detection"
        return "malware_feature_classification"

    def _is_relative_to(self, child: Path, parent: Path) -> bool:
        try:
            child.relative_to(parent)
            return True
        except ValueError:
            return False
