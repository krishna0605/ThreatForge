from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from experiments.analysis.case_studies import select_case_studies
from experiments.analysis.curves import pr_curve_table, roc_curve_table
from experiments.analysis.errors import error_tables
from experiments.analysis.loader import load_analysis_context
from experiments.analysis.metrics_ext import (
    binary_metrics,
    dataset_summary,
    model_comparison,
    multiclass_metrics,
    soc_metrics,
)
from experiments.analysis.plots import write_analysis_plots
from experiments.analysis.schemas import AnalysisOptions
from experiments.analysis.tables import write_tables
from experiments.analysis.thresholds import threshold_tradeoffs


def analyze_run(
    run_dir: str | Path,
    model_name: str,
    options: AnalysisOptions | None = None,
) -> Path:
    options = options or AnalysisOptions()
    context = load_analysis_context(run_dir, model_name)
    output_dir = context["run_dir"] / "analysis" / model_name
    tables_dir = output_dir / "tables"
    plots_dir = output_dir / "plots"
    output_dir.mkdir(parents=True, exist_ok=True)

    y_true = context["test"][context["target"]].astype(int)
    y_pred = context["predictions"][context["prediction_column"]].astype(int)
    y_score = _score(context)
    binary = pd.DataFrame([binary_metrics(y_true, y_pred, y_score)])
    multiclass = multiclass_metrics(context["test"], y_pred)
    thresholds = threshold_tradeoffs(y_true, y_score, options.threshold_step)
    errors = error_tables(context, options.top_k_errors, options.high_confidence_threshold)
    cases = select_case_studies(context, options.top_k_case_studies)
    top_features = _top_features(context)
    soc = soc_metrics(
        y_true,
        y_pred,
        y_score,
        context["model_metrics"],
        bool(context["explanations"]),
        len(context["explanations"]),
    )
    latency = pd.DataFrame(
        [
            {
                "model": model_name,
                "latency_ms_per_sample": context["model_metrics"].get("latency_ms_per_sample"),
                "train_seconds": context["model_metrics"].get("train_seconds"),
            }
        ]
    )

    tables = {
        "dataset_summary": dataset_summary(context),
        "model_comparison": model_comparison(context["metrics"]),
        "binary_metrics": binary,
        "multiclass_metrics": multiclass,
        "soc_metrics": soc,
        "latency": latency,
        "threshold_tradeoffs": thresholds,
        "false_positives": errors["false_positives"],
        "false_negatives": errors["false_negatives"],
        "high_confidence_errors": errors["high_confidence_errors"],
        "class_confusion": errors["class_confusion"],
        "top_features": top_features,
        "case_studies": cases,
        "roc_curve": roc_curve_table(y_true, y_score),
        "pr_curve": pr_curve_table(y_true, y_score),
    }
    write_tables(tables_dir, tables)
    plots = write_analysis_plots(plots_dir, y_true, y_pred, y_score, thresholds, errors, top_features)
    limitations = _limitations(context, y_score)
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(context["run_dir"]),
        "model": model_name,
        "dataset_id": context["metrics"].get("dataset_id"),
        "task": context["metrics"].get("task"),
        "analysis_dir": str(output_dir),
        "score_available": y_score is not None,
        "explanations_available": bool(context["explanations"]),
        "table_files": sorted(f"{name}.csv" for name in tables),
        "plot_files": plots,
        "binary_metrics": binary.iloc[0].to_dict(),
        "false_positive_count": int(len(errors["false_positives"])),
        "false_negative_count": int(len(errors["false_negatives"])),
        "high_confidence_error_count": int(len(errors["high_confidence_errors"])),
        "case_study_count": int(len(cases)),
        "dataset_warnings": {
            "leakage_warnings": context["split_metadata"].get("leakage_warnings", []),
            "known_limitations": context["split_metadata"].get("known_limitations", []),
            "dropped_columns": context["split_metadata"].get("dropped_columns", []),
        },
        "limitations": limitations,
    }
    _write_json(output_dir / "analysis_summary.json", summary)
    return output_dir


def _score(context: dict[str, Any]):
    score_column = context["score_column"]
    if not score_column:
        return None
    return context["predictions"][score_column].astype(float)


def _top_features(context: dict[str, Any]) -> pd.DataFrame:
    if not context["explanations"]:
        return pd.DataFrame(columns=["feature", "count", "mean_abs_impact"])
    rows = []
    for explanation in context["explanations"].values():
        for feature in explanation.get("top_features", []):
            rows.append(
                {
                    "feature": feature.get("feature"),
                    "impact": abs(float(feature.get("impact", 0))),
                }
            )
    if not rows:
        return pd.DataFrame(columns=["feature", "count", "mean_abs_impact"])
    frame = pd.DataFrame(rows)
    return (
        frame.groupby("feature")
        .agg(count=("feature", "size"), mean_abs_impact=("impact", "mean"))
        .reset_index()
        .sort_values(["count", "mean_abs_impact"], ascending=False)
    )


def _limitations(context: dict[str, Any], y_score) -> list[str]:
    limitations: list[str] = []
    if y_score is None:
        limitations.append("No model score column was available, so ROC/PR and threshold analysis were skipped.")
    if not context["explanations"]:
        limitations.append("Phase 7 explanations were not available, so case studies do not include explanation top features.")
    if "target_multiclass" not in context["test"].columns:
        limitations.append("No target_multiclass column was available, so multiclass analysis is empty.")
    if not limitations:
        limitations.append("Analysis is based on saved run artifacts and should be reviewed before reporting final claims.")
    return limitations


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
