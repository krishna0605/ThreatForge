import json

import pandas as pd

from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
from experiments.io import split_xy
from experiments.runner import run_experiment


METRICS = [
    "accuracy",
    "precision",
    "recall",
    "f1",
    "roc_auc",
    "pr_auc",
    "false_positive_rate",
    "false_negative_rate",
    "latency_ms_per_sample",
]


def _write_xgboost_config(tmp_path, dataset_id, task, processed_dir, output_dir):
    payload = {
        "experiment_id": f"{dataset_id}_xgboost_test",
        "dataset_id": dataset_id,
        "task": task,
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "model_stage": "phase_6_improved",
        "models": ["xgboost_classifier"],
        "params": {
            "xgboost_classifier": {
                "n_estimators": 8,
                "max_depth": 2,
                "learning_rate": 0.2,
            }
        },
        "metrics": METRICS,
    }
    path = tmp_path / f"{dataset_id}_xgboost_config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_processed_splits(processed_dir, dataset_id, features):
    processed_dir.mkdir(parents=True)
    rows = []
    for index in range(30):
        target = 0 if index % 2 == 0 else 1
        row = {
            feature: (index + position) * (2 if target else 1)
            for position, feature in enumerate(features, start=1)
        }
        row["target_binary"] = target
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.iloc[:20].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[20:24].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[24:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(
        json.dumps(
            {
                "dataset_id": dataset_id,
                "features": features,
                "targets": ["target_binary"],
            }
        ),
        encoding="utf-8",
    )


def test_xgboost_trains_and_writes_improved_artifacts(tmp_path):
    processed_dir = tmp_path / "processed" / "cicids2017"
    output_dir = tmp_path / "runs"
    _write_processed_splits(processed_dir, "cicids2017", ["duration", "flow_bytes_s", "packet_count"])
    config = load_experiment_config(
        _write_xgboost_config(
            tmp_path,
            "cicids2017",
            "network_anomaly_detection",
            processed_dir,
            output_dir,
        )
    )

    run_dir = run_experiment(config)

    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    xgb_metrics = metrics["models"]["xgboost_classifier"]
    assert xgb_metrics["status"] == "ok"
    assert xgb_metrics["model_family"] == "improved"
    assert xgb_metrics["model_stage"] == "phase_6_improved"
    assert xgb_metrics["roc_auc"] is not None
    assert xgb_metrics["pr_auc"] is not None
    assert (run_dir / "models" / "xgboost_classifier.joblib").exists()
    assert (run_dir / "predictions_test.parquet").exists()
    assert (run_dir / "tables" / "model_comparison.csv").exists()


def test_cli_run_works_for_synthetic_network_malware_and_stego_splits(tmp_path):
    cases = [
        ("cicids2017", "network_anomaly_detection", ["duration", "flow_bytes_s"]),
        ("ember", "malware_feature_classification", ["entropy", "imports", "sections"]),
        ("generated_lsb_stego", "steganography_detection", ["lsb_ratio", "chi_square"]),
    ]
    for dataset_id, task, features in cases:
        processed_dir = tmp_path / "processed" / dataset_id
        output_dir = tmp_path / "runs" / dataset_id
        _write_processed_splits(processed_dir, dataset_id, features)
        config_path = _write_xgboost_config(tmp_path, dataset_id, task, processed_dir, output_dir)

        assert cli_main(["run", "--config", str(config_path)]) == 0
        run_dirs = list(output_dir.iterdir())
        assert len(run_dirs) == 1
        assert (run_dirs[0] / "metrics.json").exists()


def test_compare_displays_baseline_and_improved_metrics(tmp_path, capsys):
    baseline_dir = tmp_path / "experiments" / "metrics" / "baseline_run"
    improved_dir = tmp_path / "experiments" / "metrics" / "improved_run"
    baseline_dir.mkdir(parents=True)
    improved_dir.mkdir(parents=True)
    payload_base = {
        "experiment_id": "baseline",
        "models": {
            "random_forest": {
                "status": "ok",
                "model_family": "baseline",
                "model_stage": "phase_5_baseline",
                "accuracy": 0.8,
            }
        },
    }
    payload_improved = {
        "experiment_id": "improved",
        "models": {
            "xgboost_classifier": {
                "status": "ok",
                "model_family": "improved",
                "model_stage": "phase_6_improved",
                "accuracy": 0.9,
            }
        },
    }
    (baseline_dir / "metrics.json").write_text(json.dumps(payload_base), encoding="utf-8")
    (improved_dir / "metrics.json").write_text(json.dumps(payload_improved), encoding="utf-8")

    assert cli_main(["compare", "--metrics-dir", str(tmp_path / "experiments" / "metrics")]) == 0
    output = capsys.readouterr().out
    assert "random_forest" in output
    assert "xgboost_classifier" in output


def test_split_xy_rejects_processed_data_without_numeric_features():
    frame = pd.DataFrame(
        {
            "source_image_id": ["img-a", "img-b"],
            "target_binary": [0, 1],
        }
    )

    try:
        split_xy(frame, ["source_image_id"], "target_binary")
    except ValueError as exc:
        assert "Processed dataset has no usable feature columns" in str(exc)
    else:
        raise AssertionError("Expected nonnumeric feature validation failure")
