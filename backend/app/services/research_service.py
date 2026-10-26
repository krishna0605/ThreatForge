"""Read-only access to the research datasets, runs and results."""
from __future__ import annotations

import json
import logging
import math
import os
import uuid
from functools import lru_cache
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from ..supabase_client import supabase

logger = logging.getLogger("threatforge.research")

MANIFEST_RELATIVE_PATH = Path("datasets") / "dataset_manifest.json"
# Docker images are built from backend/ only, so a copy of the manifest ships there.
BUNDLED_RESEARCH_ROOT = Path(__file__).resolve().parents[2] / "research_bundle"


RESEARCH_TITLE = (
    "ThreatForge: Explainable AI for Malware, Steganography, "
    "and Network Anomaly Detection in SOC Workflows"
)
PRIMARY_TASK = "network_anomaly_detection"


@lru_cache(maxsize=1)
def repo_root() -> Path:
    """Locate the directory holding datasets/dataset_manifest.json.

    Order: RESEARCH_ROOT env var, the nearest ancestor of this file (a source
    checkout), then the research bundle copied into the backend image.
    """
    override = os.getenv("RESEARCH_ROOT")
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    for ancestor in here.parents:
        if (ancestor / MANIFEST_RELATIVE_PATH).is_file():
            return ancestor
    if (BUNDLED_RESEARCH_ROOT / MANIFEST_RELATIVE_PATH).is_file():
        return BUNDLED_RESEARCH_ROOT
    return here.parents[3] if len(here.parents) > 3 else here.parents[-1]


def safe_repo_relative(path: str | None) -> str | None:
    """Return repo-relative paths only; never leak absolute local paths."""
    if not path:
        return None
    candidate = Path(path)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(repo_root()).as_posix()
        except ValueError:
            return None
    # Results can come from a computer with another system, where full paths look different.
    if PureWindowsPath(path).drive or PurePosixPath(path).is_absolute() or '..' in candidate.parts:
        return None
    return candidate.as_posix()


def load_dataset_manifest() -> dict[str, Any]:
    path = repo_root() / MANIFEST_RELATIVE_PATH
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("research dataset manifest not found under %s", repo_root())
        return {"datasets": []}


def _owner_filter(user_id: str | None) -> str:
    """PostgREST `or` filter mirroring the RLS policy: shared rows or the caller's own."""
    try:
        safe_id = str(uuid.UUID(str(user_id)))
    except (TypeError, ValueError):
        return "user_id.is.null"
    return f"user_id.is.null,user_id.eq.{safe_id}"


def _visible_experiment_ids(user_id: str | None) -> list[str]:
    rows = (
        supabase.table("research_experiments")
        .select("id")
        .or_(_owner_filter(user_id))
        .execute()
        .data
        or []
    )
    return [row["id"] for row in rows if row.get("id")]


def _is_visible(row: dict[str, Any], user_id: str | None) -> bool:
    owner = row.get("user_id")
    return owner is None or (user_id is not None and str(owner) == str(user_id))


def list_datasets(filters: dict[str, str | None]) -> list[dict[str, Any]]:
    manifest = load_dataset_manifest()
    datasets = []
    for record in manifest.get("datasets", []):
        item = {
            "dataset_id": record.get("dataset_id"),
            "name": record.get("name"),
            "priority": record.get("priority"),
            "task": record.get("task"),
            "status": record.get("status"),
            "source_url": record.get("source_url"),
            "raw_path": safe_repo_relative(record.get("raw_path")),
            "processed_path": safe_repo_relative(record.get("processed_path")),
            "contains_malware_binaries": bool(record.get("contains_malware_binaries")),
            "safe_to_handle_on_dev_machine": bool(record.get("safe_to_handle_on_dev_machine")),
            "card_path": f"datasets/cards/{record.get('dataset_id')}.md",
            "notes": record.get("notes"),
        }
        if filters.get("task") and item["task"] != filters["task"]:
            continue
        if filters.get("priority") and item["priority"] != filters["priority"]:
            continue
        if filters.get("status") and item["status"] != filters["status"]:
            continue
        datasets.append(item)
    return datasets


def overview(user_id: str | None = None) -> dict[str, Any]:
    datasets_count = len(load_dataset_manifest().get("datasets", []))
    try:
        visible_ids = _visible_experiment_ids(user_id)
    except Exception:
        visible_ids = []
    experiments_count = len(visible_ids)
    models_count = _count("model_versions", visible_ids)
    outputs_count = _count("model_outputs", visible_ids)
    latest = _latest_experiment(user_id)
    questions = _research_questions()
    return {
        "title": RESEARCH_TITLE,
        "primary_task": PRIMARY_TASK,
        "summary": _research_summary(),
        "research_questions": questions,
        "counts": {
            "datasets": datasets_count,
            "experiments": experiments_count,
            "models": models_count,
            "sample_outputs": outputs_count,
        },
        "latest_experiment": latest,
        "artifact_status": {
            "datasets_documented": datasets_count > 0,
            "experiments_indexed": experiments_count > 0,
            "results_available": models_count > 0,
            "explanations_available": _has_outputs_with_explanations(visible_ids),
            "error_analysis_available": _has_error_outputs(visible_ids),
        },
    }


def list_experiments(
    filters: dict[str, str | None], page: int, per_page: int, user_id: str | None = None
) -> dict[str, Any]:
    page = max(page, 1)
    per_page = min(max(per_page, 1), 100)
    query = supabase.table("research_experiments").select("*", count="exact").or_(_owner_filter(user_id))
    if filters.get("model"):
        model_rows = (
            supabase.table("model_versions")
            .select("experiment_id")
            .eq("model_name", filters["model"])
            .execute()
            .data
            or []
        )
        experiment_ids = [row["experiment_id"] for row in model_rows if row.get("experiment_id")]
        if not experiment_ids:
            return {
                "experiments": [],
                "pagination": {"page": page, "per_page": per_page, "total": 0, "pages": 0},
            }
        query = query.in_("id", experiment_ids)
    for key in ("dataset_id", "task", "status"):
        if filters.get(key):
            query = query.eq(key, filters[key])
    if filters.get("stage"):
        query = query.eq("model_stage", filters["stage"])
    query = query.order("created_at", desc=True)
    start = (page - 1) * per_page
    result = query.range(start, start + per_page - 1).execute()
    data = [_format_experiment(row) for row in (result.data or [])]
    total = result.count if result.count is not None else len(data)
    return {
        "experiments": data,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": math.ceil(total / per_page) if total else 0,
        },
    }


def get_experiment(identifier: str, user_id: str | None = None) -> dict[str, Any] | None:
    row = _single_by("research_experiments", "id", identifier)
    if not row:
        row = _single_by("research_experiments", "run_id", identifier)
    if not row or not _is_visible(row, user_id):
        return None
    models = (
        supabase.table("model_versions")
        .select("*")
        .eq("experiment_id", row["id"])
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    payload = _format_experiment(row)
    payload["models"] = [_format_model(model) for model in models]
    payload["artifact_availability"] = {
        "metrics": bool(row.get("metrics_path")),
        "analysis": bool(row.get("analysis_path")),
        "explanations": bool(row.get("explanations_path")),
    }
    return payload


def results(filters: dict[str, str | None], user_id: str | None = None) -> dict[str, Any]:
    visible_ids = _visible_experiment_ids(user_id)
    if not visible_ids:
        return {"filters": {k: v for k, v in filters.items() if v}, "metrics": [], "limitations": []}
    query = (
        supabase.table("model_versions")
        .select("*, research_experiments(run_id, experiment_id, limitations)")
        .in_("experiment_id", visible_ids)
    )
    for key in ("dataset_id", "task"):
        if filters.get(key):
            query = query.eq(key, filters[key])
    if filters.get("model"):
        query = query.eq("model_name", filters["model"])
    if filters.get("stage"):
        query = query.eq("model_stage", filters["stage"])
    rows = query.order("created_at", desc=True).execute().data or []
    metrics = []
    limitations: list[str] = []
    for row in rows:
        metric = dict(row.get("metrics_summary") or {})
        experiment = row.get("research_experiments") or {}
        limitations.extend(experiment.get("limitations") or [])
        metrics.append(
            {
                "experiment_id": experiment.get("experiment_id"),
                "run_id": experiment.get("run_id"),
                "model_name": row.get("model_name"),
                "model_stage": row.get("model_stage"),
                "task": row.get("task"),
                "dataset_id": row.get("dataset_id"),
                "accuracy": metric.get("accuracy"),
                "precision": metric.get("precision"),
                "recall": metric.get("recall"),
                "f1": metric.get("f1"),
                "roc_auc": metric.get("roc_auc"),
                "pr_auc": metric.get("pr_auc"),
                "false_positive_rate": metric.get("false_positive_rate"),
                "false_negative_rate": metric.get("false_negative_rate"),
                "latency_ms_per_sample": metric.get("latency_ms_per_sample"),
            }
        )
    return {"filters": {k: v for k, v in filters.items() if v}, "metrics": metrics,
            "limitations": list(dict.fromkeys(limitations))}


def _once(rows: list[dict[str, Any]], *names: str) -> list[dict[str, Any]]:
    """Rows without repeats: several runs of one model contain the same sample."""
    kept: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        kept.setdefault(tuple(row.get(name) for name in names), row)
    return list(kept.values())


def explained_samples(user_id: str | None = None) -> dict[str, Any]:
    """The samples that have reasons for the answer of a model. Mistakes are stored without reasons."""
    visible_ids = _visible_experiment_ids(user_id)
    rows = supabase.table("model_outputs") \
        .select("sample_id, model_name, dataset_id, prediction_label") \
        .in_("experiment_id", visible_ids).is_("error_type", "null") \
        .order("dataset_id").order("sample_id").limit(500).execute().data or [] if visible_ids else []
    return {"samples": _once(rows, "model_name", "dataset_id", "sample_id")}


def explainability(
    sample_id: str, filters: dict[str, str | None], user_id: str | None = None
) -> dict[str, Any] | None:
    visible_ids = _visible_experiment_ids(user_id)
    if not visible_ids:
        return None
    query = supabase.table("model_outputs").select("*, research_experiments(run_id, experiment_id)")
    query = query.eq("sample_id", sample_id).in_("experiment_id", visible_ids)
    if filters.get("model"):
        query = query.eq("model_name", filters["model"])
    rows = query.limit(20).execute().data or []
    if filters.get("run_id"):
        rows = [row for row in rows if (row.get("research_experiments") or {}).get("run_id") == filters["run_id"]]
    if filters.get("experiment_id"):
        rows = [
            row
            for row in rows
            if (row.get("research_experiments") or {}).get("experiment_id") == filters["experiment_id"]
            or row.get("experiment_id") == filters["experiment_id"]
        ]
    if not rows:
        return None
    row = min(rows, key=lambda row: row.get("error_type") is not None)
    explanation = row.get("explanation") or {}
    return {
        "sample_id": row.get("sample_id"),
        "model": row.get("model_name"),
        "dataset_id": row.get("dataset_id"),
        "prediction": row.get("prediction"),
        "prediction_label": row.get("prediction_label"),
        "confidence": row.get("confidence"),
        "risk_score": row.get("risk_score"),
        "top_features": row.get("top_features") or [],
        "rule_matches": row.get("rule_matches") or [],
        "analyst_explanation": explanation.get("analyst_explanation"),
        "recommended_action": explanation.get("recommended_action"),
        "limitations": explanation.get("limitations") or [],
    }


def error_analysis(filters: dict[str, str | None], limit: int, user_id: str | None = None) -> dict[str, Any]:
    limit = min(max(limit, 1), 100)
    visible_ids = _visible_experiment_ids(user_id)
    if not visible_ids:
        return {
            "summary": {
                "false_positive_count": 0,
                "false_negative_count": 0,
                "high_confidence_error_count": 0,
                "case_study_count": 0,
            },
            "errors": [],
            "threshold_tradeoffs": [],
            "limitations": ["No indexed error-analysis outputs are available yet."],
        }
    query = (
        supabase.table("model_outputs")
        .select("*, research_experiments(run_id, experiment_id)")
        .in_("experiment_id", visible_ids)
    )
    if filters.get("model"):
        query = query.eq("model_name", filters["model"])
    if filters.get("error_type"):
        query = query.eq("error_type", filters["error_type"])
    rows = query.order("confidence", desc=True).limit(limit * 3).execute().data or []
    if filters.get("run_id"):
        rows = [row for row in rows if (row.get("research_experiments") or {}).get("run_id") == filters["run_id"]]
    if filters.get("experiment_id"):
        rows = [
            row
            for row in rows
            if (row.get("research_experiments") or {}).get("experiment_id") == filters["experiment_id"]
            or row.get("experiment_id") == filters["experiment_id"]
        ]
    rows = _once(rows, "error_type", "model_name", "dataset_id", "sample_id")[:limit]
    summary = {
        "false_positive_count": sum(1 for row in rows if row.get("error_type") == "false_positive"),
        "false_negative_count": sum(1 for row in rows if row.get("error_type") == "false_negative"),
        "high_confidence_error_count": sum(1 for row in rows if row.get("error_type") == "high_confidence_error"),
        "case_study_count": sum(1 for row in rows if row.get("error_type") == "case_study"),
    }
    return {
        "summary": summary,
        "errors": [_format_output(row) for row in rows],
        "threshold_tradeoffs": [],
        "limitations": [] if rows else ["No indexed error-analysis outputs are available yet."],
    }


def _count(table: str, experiment_ids: list[str]) -> int:
    if not experiment_ids:
        return 0
    try:
        result = (
            supabase.table(table)
            .select("id", count="exact", head=True)
            .in_("experiment_id", experiment_ids)
            .execute()
        )
        return int(result.count or 0)
    except Exception:
        return 0


def _latest_experiment(user_id: str | None = None) -> dict[str, Any] | None:
    try:
        rows = (
            supabase.table("research_experiments")
            .select("*")
            .or_(_owner_filter(user_id))
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data
            or []
        )
        return _format_experiment(rows[0]) if rows else None
    except Exception:
        return None


def _has_outputs_with_explanations(experiment_ids: list[str]) -> bool:
    if not experiment_ids:
        return False
    try:
        rows = (
            supabase.table("model_outputs").select("id").in_("experiment_id", experiment_ids)
            .neq("explanation", {}).limit(1).execute().data
            or []
        )
        return bool(rows)
    except Exception:
        return False


def _has_error_outputs(experiment_ids: list[str]) -> bool:
    if not experiment_ids:
        return False
    try:
        rows = (
            supabase.table("model_outputs").select("id").in_("experiment_id", experiment_ids)
            .not_.is_("error_type", "null").limit(1).execute().data
            or []
        )
        return bool(rows)
    except Exception:
        return False


def _single_by(table: str, column: str, value: str) -> dict[str, Any] | None:
    try:
        rows = supabase.table(table).select("*").eq(column, value).limit(1).execute().data or []
        return rows[0] if rows else None
    except Exception:
        return None


def _experiment_has_model(experiment_id: str, model: str) -> bool:
    rows = (
        supabase.table("model_versions")
        .select("id")
        .eq("experiment_id", experiment_id)
        .eq("model_name", model)
        .limit(1)
        .execute()
        .data
        or []
    )
    return bool(rows)


def _research_summary() -> str:
    return (
        "ThreatForge is an applied cybersecurity research prototype focused on explainable "
        "network anomaly detection for SOC-style workflows, with malware feature classification "
        "and steganography detection as secondary research modules."
    )


def _research_questions() -> list[str]:
    return [
        "Can ThreatForge support explainable ML-based threat detection in SOC-style workflows "
        "using public cybersecurity datasets?",
        "How accurately do ML models detect network anomalies, malware-like feature patterns, "
        "and steganographic indicators?",
        "How do improved models compare with simple baselines and rule-based methods?",
        "Can SHAP/LIME/feature-importance explanations make predictions more interpretable?",
        "Which classes and feature patterns cause false positives and false negatives?",
        "Can raw predictions be converted into useful analyst-facing reports with confidence, "
        "evidence, and recommended action?",
    ]


def _format_experiment(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "experiment_id": row.get("experiment_id"),
        "run_id": row.get("run_id"),
        "task": row.get("task"),
        "dataset_id": row.get("dataset_id"),
        "model_stage": row.get("model_stage"),
        "seed": row.get("seed"),
        "status": row.get("status"),
        "config_path": safe_repo_relative(row.get("config_path")),
        "run_dir": safe_repo_relative(row.get("run_dir")),
        "metrics_path": safe_repo_relative(row.get("metrics_path")),
        "analysis_path": safe_repo_relative(row.get("analysis_path")),
        "explanations_path": safe_repo_relative(row.get("explanations_path")),
        "metrics_summary": row.get("metrics_summary") or {},
        "artifact_paths": row.get("artifact_paths") or {},
        "dataset_summary": row.get("dataset_summary") or {},
        "limitations": row.get("limitations") or [],
        "created_at": row.get("created_at"),
        "indexed_at": row.get("indexed_at"),
    }


def _format_model(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "model_name": row.get("model_name"),
        "model_version": row.get("model_version"),
        "task": row.get("task"),
        "dataset_id": row.get("dataset_id"),
        "model_family": row.get("model_family"),
        "model_stage": row.get("model_stage"),
        "model_type": row.get("model_type"),
        "artifact_path": safe_repo_relative(row.get("artifact_path")),
        "model_card_path": safe_repo_relative(row.get("model_card_path")),
        "training_dataset": safe_repo_relative(row.get("training_dataset")),
        "hyperparameters": row.get("hyperparameters") or {},
        "metrics_summary": row.get("metrics_summary") or {},
        "explainability_summary": row.get("explainability_summary") or {},
        "analysis_summary": row.get("analysis_summary") or {},
        "is_active": bool(row.get("is_active")),
    }


def _format_output(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "sample_id": row.get("sample_id"),
        "row_id": row.get("row_id"),
        "task": row.get("task"),
        "dataset_id": row.get("dataset_id"),
        "model_name": row.get("model_name"),
        "prediction": row.get("prediction"),
        "prediction_label": row.get("prediction_label"),
        "true_label": row.get("true_label"),
        "confidence": row.get("confidence"),
        "risk_score": row.get("risk_score"),
        "error_type": row.get("error_type"),
        "top_features": row.get("top_features") or [],
        "rule_matches": row.get("rule_matches") or [],
    }
