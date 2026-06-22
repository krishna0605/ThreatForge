"""Research-facing ML-service API endpoints."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.metrics import EXPLANATION_LATENCY, EXPLANATION_TOTAL, RESEARCH_API_TOTAL
from app.core.security import get_api_key
from app.services.research_artifacts import ResearchArtifactError, ResearchArtifactService

research_router = APIRouter(prefix="/research", tags=["research"])


class ExplainRequest(BaseModel):
    run_dir: str
    model: str
    sample_count: int = Field(default=20, ge=1, le=100)
    top_k: int = Field(default=5, ge=1, le=20)


def _error(code: str, message: str, status_code: int, details: dict[str, Any] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details or {}}},
    )


def _artifact_error(exc: ResearchArtifactError) -> JSONResponse:
    return _error(exc.code, exc.message, exc.status_code, exc.details)


def _run_explanation(run_dir: Path, model_name: str, sample_count: int, top_k: int) -> Path:
    from app.explainability.service import explain_run

    return explain_run(run_dir, model_name, sample_count=sample_count, top_k=top_k)


@research_router.get("/metrics")
def get_research_metrics(
    dataset_id: str | None = None,
    task: str | None = None,
    model: str | None = None,
    stage: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    api_key: str = Depends(get_api_key),
):
    try:
        rows = ResearchArtifactService().list_metric_rows(
            dataset_id=dataset_id,
            task=task,
            model=model,
            stage=stage,
            limit=limit,
        )
        RESEARCH_API_TOTAL.labels(endpoint="metrics", status="ok").inc()
        return {
            "metrics": rows,
            "filters": {
                "dataset_id": dataset_id,
                "task": task,
                "model": model,
                "stage": stage,
            },
            "artifact_status": {
                "metrics_available": bool(rows),
                "real_results_reviewed": False,
            },
            "limitations": [
                "Metrics are loaded from local generated research artifacts and should be reviewed before being claimed as final results."
            ] if rows else [
                "No local experiment metrics were found. Run Phase 5 or Phase 6 experiments first."
            ],
        }
    except ResearchArtifactError as exc:
        RESEARCH_API_TOTAL.labels(endpoint="metrics", status="failed").inc()
        return _artifact_error(exc)


@research_router.get("/models")
def get_research_models(
    source: str = Query(default="all", pattern="^(all|runtime|research)$"),
    task: str | None = None,
    active_only: bool = False,
    api_key: str = Depends(get_api_key),
):
    try:
        payload = ResearchArtifactService().list_models(source=source, task=task, active_only=active_only)
        RESEARCH_API_TOTAL.labels(endpoint="models", status="ok").inc()
        return payload
    except ResearchArtifactError as exc:
        RESEARCH_API_TOTAL.labels(endpoint="models", status="failed").inc()
        return _artifact_error(exc)


@research_router.post("/explain")
def explain_research_run(payload: ExplainRequest, api_key: str = Depends(get_api_key)):
    service = ResearchArtifactService()
    model_name = payload.model
    start = time.time()
    status = "ok"
    try:
        run_dir = service.resolve_run_dir(payload.run_dir)
        service.validate_model_in_run(run_dir, model_name)
        explanations_dir = _run_explanation(run_dir, model_name, payload.sample_count, payload.top_k)
        run_id = run_dir.name
        RESEARCH_API_TOTAL.labels(endpoint="explain", status="ok").inc()
        return {
            "status": "ok",
            "run_id": run_id,
            "model": model_name,
            "sample_count": payload.sample_count,
            "top_k": payload.top_k,
            "explanations_path": service.relative_path(explanations_dir),
            "summary_path": service.relative_path(Path(explanations_dir) / "explanation_summary.json"),
            "quality_path": service.relative_path(Path(explanations_dir) / "explanation_quality.json"),
            "limitations": [
                "Generated explanations are research artifacts and should not be treated as proof of malicious activity."
            ],
        }
    except ResearchArtifactError as exc:
        status = "failed"
        RESEARCH_API_TOTAL.labels(endpoint="explain", status="failed").inc()
        return _artifact_error(exc)
    except Exception:
        status = "failed"
        RESEARCH_API_TOTAL.labels(endpoint="explain", status="failed").inc()
        return _error(
            "research_explanation_failed",
            "Explanation generation failed for the requested research run.",
            500,
        )
    finally:
        EXPLANATION_LATENCY.labels(mode="research_run", model=model_name or "unknown", status=status).observe(time.time() - start)
        EXPLANATION_TOTAL.labels(mode="research_run", model=model_name or "unknown", status=status).inc()
