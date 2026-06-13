from __future__ import annotations

import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd

from experiments.config import ExperimentConfig, resolve_repo_path
from experiments.io import infer_feature_columns, load_processed_splits, split_xy, write_json
from experiments.metrics import compute_binary_metrics
from experiments.models.baseline_factory import build_model
from experiments.reporting.plots import write_confusion_matrix_plot
from experiments.reporting.tables import write_baseline_table, write_model_table


def run_experiment(config: ExperimentConfig) -> Path:
    train, _val, test, split_metadata = load_processed_splits(config)
    features = infer_feature_columns(config, split_metadata, train)
    x_train, y_train = split_xy(train, features, config.target)
    x_test, y_test = split_xy(test, features, config.target)

    run_dir = _create_run_dir(config)
    models_dir = run_dir / "models"
    plots_dir = run_dir / "plots"
    tables_dir = run_dir / "tables"
    models_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(config.config_path, run_dir / "config.json")
    predictions = pd.DataFrame({"row_id": list(range(len(y_test))), "target_binary": y_test.to_numpy()})
    metrics_payload = {
        "experiment_id": config.experiment_id,
        "dataset_id": config.dataset_id,
        "seed": config.seed,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task": config.task,
        "model_stage": config.model_stage,
        "split_source": str(resolve_repo_path(config, config.processed_dir) / "metadata.json"),
        "features": features,
        "models": {},
    }

    for model_name in config.models:
        try:
            model_params = config.params.get(model_name, {})
            model = build_model(model_name, config.seed, model_params)
            started = time.perf_counter()
            model.fit(x_train, y_train)
            train_seconds = time.perf_counter() - started

            predict_started = time.perf_counter()
            y_pred = model.predict(x_test)
            latency_ms = ((time.perf_counter() - predict_started) * 1000) / max(len(x_test), 1)
            y_score = model.score_samples(x_test)
            model_metrics = compute_binary_metrics(y_test, y_pred, y_score, latency_ms)
            model_metrics.update(
                {
                    "status": "ok",
                    "model_type": model.model_type,
                    "model_family": model.model_family,
                    "model_stage": config.model_stage,
                    "hyperparameters": getattr(model.estimator, "get_params", lambda: {})(),
                    "model_metadata": model.get_metadata(),
                    "train_seconds": float(train_seconds),
                }
            )
            joblib.dump(model.estimator, models_dir / f"{model_name}.joblib")
            write_confusion_matrix_plot(model_name, model_metrics["confusion_matrix"], plots_dir / f"confusion_matrix_{model_name}.png")
            predictions[f"{model_name}_prediction"] = y_pred
            if y_score is not None:
                predictions[f"{model_name}_score"] = y_score
            if hasattr(model.estimator, "risk_components"):
                for component_name, values in model.estimator.risk_components(x_test).items():
                    predictions[f"{model_name}_{component_name}"] = values
            metrics_payload["models"][model_name] = model_metrics
        except Exception as exc:
            metrics_payload["models"][model_name] = {
                "status": "failed",
                "model_family": _model_family_for_name(model_name),
                "model_stage": config.model_stage,
                "error": str(exc),
            }

    predictions.to_parquet(run_dir / "predictions_test.parquet", index=False)
    write_json(run_dir / "metrics.json", metrics_payload)
    metrics_dir = _experiment_metrics_dir(config) / run_dir.name
    metrics_dir.mkdir(parents=True, exist_ok=True)
    write_json(metrics_dir / "metrics.json", metrics_payload)
    write_json(
        run_dir / "run_metadata.json",
        {
            "experiment_id": config.experiment_id,
            "dataset_id": config.dataset_id,
            "task": config.task,
            "seed": config.seed,
            "created_at": metrics_payload["created_at"],
            "processed_dir": str(resolve_repo_path(config, config.processed_dir)),
            "row_counts": {
                "train": int(len(train)),
                "test": int(len(test)),
            },
            "feature_count": len(features),
            "models": config.models,
            "model_stage": config.model_stage,
            "params": config.params,
        },
    )
    write_baseline_table(metrics_payload, tables_dir / "baseline_comparison.csv")
    write_model_table(metrics_payload, tables_dir / "model_comparison.csv")
    return run_dir


def _create_run_dir(config: ExperimentConfig) -> Path:
    output_dir = resolve_repo_path(config, config.output_dir)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = output_dir / f"{config.experiment_id}_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir


def _experiment_metrics_dir(config: ExperimentConfig) -> Path:
    return (config.repo_root / "experiments" / "metrics").resolve()


def _model_family_for_name(model_name: str) -> str:
    improved = {
        "xgboost_classifier",
        "lightgbm_classifier",
        "mlp_classifier",
        "autoencoder_anomaly",
        "hybrid_yara_ml_risk",
        "stego_statistical_ensemble",
        "stego_small_cnn",
    }
    return "improved" if model_name in improved else "baseline"
