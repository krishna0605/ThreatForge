from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.explainability.analyst_summary import (
    build_analyst_summary,
    default_limitations,
    prediction_label,
    recommended_action,
)
from app.explainability.feature_importance import (
    explain_with_coefficients,
    explain_with_feature_importance,
    reconstruction_error_features,
)
from app.explainability.lime_explainer import explain_with_lime
from app.explainability.quality import evaluate_explanation_quality, global_top_features
from app.explainability.rule_explainer import explain_rules
from app.explainability.schemas import Explanation, TopFeature
from app.explainability.shap_explainer import explain_with_shap, supports_shap


def explain_run(run_dir: str | Path, model_name: str, sample_count: int = 20, top_k: int = 5) -> Path:
    run_path = Path(run_dir).resolve()
    context = _load_context(run_path, model_name)
    explanations_dir = run_path / "explanations"
    samples_dir = explanations_dir / "samples"
    plots_dir = explanations_dir / "plots"
    samples_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)

    selected_count = min(sample_count, len(context["test"]))
    explanations: list[dict[str, Any]] = []
    method_by_model: dict[str, str] = {}
    failures: list[dict[str, str]] = []

    for sample_index in range(selected_count):
        try:
            explanation = _explain_sample(context, sample_index, top_k)
            payload = explanation.to_dict()
            method_by_model[model_name] = payload["top_features"][0].get("method", "unknown") if payload["top_features"] else "unknown"
            output_path = samples_dir / f"{model_name}_{payload['sample_id']}.json"
            _write_json(output_path, payload)
            _write_local_plot(payload, plots_dir / f"local_explanation_{model_name}_{payload['sample_id']}.png")
            explanations.append(payload)
        except Exception as exc:
            failures.append({"sample_index": str(sample_index), "error": str(exc)})

    quality = evaluate_explanation_quality(explanations, selected_count, method_by_model)
    quality["failures"] = failures
    top_features = global_top_features(explanations)
    _write_global_plot(top_features, plots_dir / f"global_feature_importance_{model_name}.png")

    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_run_dir": str(run_path),
        "model": model_name,
        "dataset": context["metrics"]["dataset_id"],
        "task": context["metrics"]["task"],
        "selected_sample_count": selected_count,
        "explained_sample_count": len(explanations),
        "method_used": method_by_model,
        "explanation_coverage": quality["coverage"],
        "top_global_features": top_features,
        "failures": failures,
        "limitations": [
            "Generated explanations are research artifacts and should not be treated as proof of malicious activity.",
            "Real case-study claims require real dataset runs and manual review.",
        ],
    }
    _write_json(explanations_dir / "explanation_summary.json", summary)
    _write_json(explanations_dir / "explanation_quality.json", quality)
    return explanations_dir


def _load_context(run_path: Path, model_name: str) -> dict[str, Any]:
    required_files = ["config.json", "metrics.json", "run_metadata.json", "predictions_test.parquet"]
    missing = [name for name in required_files if not (run_path / name).exists()]
    if missing:
        raise FileNotFoundError(f"Run directory is missing required files: {', '.join(missing)}")

    config = json.loads((run_path / "config.json").read_text(encoding="utf-8"))
    metrics = json.loads((run_path / "metrics.json").read_text(encoding="utf-8"))
    run_metadata = json.loads((run_path / "run_metadata.json").read_text(encoding="utf-8"))
    model_metrics = metrics.get("models", {}).get(model_name)
    if not model_metrics:
        raise ValueError(f"Model {model_name} is not present in metrics.json")
    if model_metrics.get("status") != "ok":
        raise ValueError(f"Model {model_name} did not complete successfully: {model_metrics.get('error', 'unknown error')}")

    model_path = run_path / "models" / f"{model_name}.joblib"
    if not model_path.exists():
        raise FileNotFoundError(f"Model artifact not found: {model_path}")

    processed_dir = Path(run_metadata.get("processed_dir") or config["processed_dir"])
    if not processed_dir.is_absolute():
        processed_dir = (run_path.parent.parent.parent / processed_dir).resolve()
    test_path = processed_dir / "test.parquet"
    train_path = processed_dir / "train.parquet"
    if not test_path.exists() or not train_path.exists():
        raise FileNotFoundError(
            f"Processed split files are missing under {processed_dir}. "
            "Run Phase 4 preprocessing and Phase 5/6 experiments before explanations."
        )

    test = pd.read_parquet(test_path)
    train = pd.read_parquet(train_path)
    features = [feature for feature in metrics.get("features", []) if feature in test.columns]
    if not features:
        target = config.get("target", "target_binary")
        features = [column for column in test.columns if column not in {target, "target_binary", "target_multiclass", "label"}]
    if not features:
        raise ValueError("Run has no usable feature list for explanations")

    train_x = train[features].apply(pd.to_numeric, errors="coerce").fillna(0)
    test_x = test[features].apply(pd.to_numeric, errors="coerce").fillna(0)
    predictions = pd.read_parquet(run_path / "predictions_test.parquet")
    target = config.get("target", "target_binary")
    y_test = test[target].astype(int) if target in test.columns else None
    return {
        "config": config,
        "metrics": metrics,
        "run_metadata": run_metadata,
        "estimator": joblib.load(model_path),
        "model_name": model_name,
        "train_x": train_x,
        "test_x": test_x,
        "test": test,
        "y_test": y_test,
        "predictions": predictions,
    }


def _explain_sample(context: dict[str, Any], sample_index: int, top_k: int) -> Explanation:
    model_name = context["model_name"]
    estimator = context["estimator"]
    train_x = context["train_x"]
    test_x = context["test_x"]
    test = context["test"]
    predictions = context["predictions"]
    config = context["config"]
    task = context["metrics"]["task"]
    dataset = context["metrics"]["dataset_id"]

    prediction_row = predictions.iloc[sample_index] if sample_index < len(predictions) else pd.Series(dtype=float)
    prediction = _prediction_for(model_name, estimator, test_x, prediction_row, sample_index)
    confidence = _confidence_for(model_name, estimator, test_x, prediction_row, sample_index)
    rule_matches, rule_features = explain_rules(test.iloc[sample_index], prediction_row)
    top_features, method = _model_explanation(context, sample_index, top_k)
    if rule_features:
        top_features = _merge_features(rule_features, top_features, top_k)
        if method == "fallback":
            method = rule_features[0].method

    if not top_features:
        raise ValueError(f"No explanation features could be generated for {model_name}")

    summary = build_analyst_summary(model_name, task, prediction, confidence, top_features, rule_matches)
    return Explanation(
        sample_id=f"test-{sample_index:06d}",
        task=task,
        dataset=dataset,
        model=model_name,
        prediction=prediction,
        prediction_label=prediction_label(prediction, task),
        confidence=confidence,
        risk_score=confidence,
        top_features=top_features,
        rule_matches=rule_matches,
        analyst_explanation=summary,
        recommended_action=recommended_action(task, prediction),
        limitations=default_limitations(method),
    )


def _model_explanation(context: dict[str, Any], sample_index: int, top_k: int) -> tuple[list[TopFeature], str]:
    model_name = context["model_name"]
    estimator = context["estimator"]
    train_x = context["train_x"]
    test_x = context["test_x"]
    y_test = context["y_test"]

    lowered = model_name.lower()
    try:
        if "autoencoder" in lowered:
            features = reconstruction_error_features(estimator, test_x, sample_index, top_k)
            return features, "reconstruction_error"
        if supports_shap(estimator, model_name) and not any(marker in lowered for marker in ("yara", "heuristic", "hybrid")):
            features = explain_with_shap(estimator, train_x, test_x, sample_index, top_k)
            return features, "shap"
        if "logistic" in lowered:
            features = explain_with_coefficients(estimator, test_x.iloc[sample_index], top_k)
            if features:
                return features, "coefficient"
        if any(marker in lowered for marker in ("mlp", "neural")):
            features = explain_with_lime(estimator, train_x, test_x, sample_index, top_k)
            return features, "lime"
    except Exception:
        pass

    if any(marker in lowered for marker in ("lsb", "chi_square", "histogram", "stego")):
        method = "heuristic"
    elif "isolation" in lowered:
        method = "anomaly_score"
    else:
        method = "fallback"
    features = explain_with_feature_importance(estimator, train_x, test_x, sample_index, y_test, top_k, method)
    return features, features[0].method if features else method


def _prediction_for(model_name: str, estimator: Any, x: pd.DataFrame, prediction_row: pd.Series, sample_index: int) -> int:
    column = f"{model_name}_prediction"
    if column in prediction_row.index:
        return int(prediction_row[column])
    return int(estimator.predict(x.iloc[[sample_index]])[0])


def _confidence_for(model_name: str, estimator: Any, x: pd.DataFrame, prediction_row: pd.Series, sample_index: int) -> float:
    for suffix in ("risk_score", "score"):
        column = f"{model_name}_{suffix}"
        if column in prediction_row.index:
            return _clip(float(prediction_row[column]))
    if hasattr(estimator, "predict_proba"):
        proba = estimator.predict_proba(x.iloc[[sample_index]])
        if proba.shape[1] > 1:
            return _clip(float(proba[0, 1]))
    if hasattr(estimator, "decision_function"):
        raw = float(estimator.decision_function(x.iloc[[sample_index]])[0])
        return _clip(1 / (1 + np.exp(-raw)))
    return 0.5


def _merge_features(primary: list[TopFeature], secondary: list[TopFeature], top_k: int) -> list[TopFeature]:
    by_name: dict[str, TopFeature] = {}
    for feature in [*primary, *secondary]:
        if feature.feature not in by_name or abs(feature.impact) > abs(by_name[feature.feature].impact):
            by_name[feature.feature] = feature
    return sorted(by_name.values(), key=lambda item: abs(item.impact), reverse=True)[:top_k]


def _write_local_plot(payload: dict[str, Any], output_path: Path) -> None:
    features = payload.get("top_features", [])[:8]
    if not features:
        return
    names = [feature["feature"] for feature in features][::-1]
    impacts = [feature["impact"] for feature in features][::-1]
    plt.figure(figsize=(6, 3))
    plt.barh(names, impacts, color=["#0f9f4d" if value >= 0 else "#d33f49" for value in impacts])
    plt.title(payload["model"].replace("_", " ").title())
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _write_global_plot(features: list[dict[str, Any]], output_path: Path) -> None:
    if not features:
        return
    names = [row["feature"] for row in features[:10]][::-1]
    impacts = [row["mean_abs_impact"] for row in features[:10]][::-1]
    plt.figure(figsize=(6, 3.5))
    plt.barh(names, impacts, color="#2b6cb0")
    plt.title("Global Feature Importance")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _clip(value: float) -> float:
    return max(0.0, min(1.0, value))
