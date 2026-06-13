import json

import pandas as pd

from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
from experiments.io import ProcessedDatasetMissingError, load_processed_splits
from experiments.runner import run_experiment


def _write_config(tmp_path, processed_dir, output_dir, models=None):
    payload = {
        "experiment_id": "network_baselines_cicids2017",
        "dataset_id": "cicids2017",
        "task": "network_anomaly_detection",
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "models": models
        or [
            "majority_classifier",
            "logistic_regression",
            "decision_tree",
            "random_forest",
            "isolation_forest",
        ],
        "metrics": [
            "accuracy",
            "precision",
            "recall",
            "f1",
            "roc_auc",
            "pr_auc",
            "false_positive_rate",
            "false_negative_rate",
            "latency_ms_per_sample",
        ],
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_synthetic_splits(processed_dir):
    processed_dir.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "duration": [1, 2, 3, 4, 50, 60, 70, 80, 5, 6, 90, 100],
            "flow_bytes_s": [10, 12, 11, 13, 900, 950, 990, 1000, 14, 15, 1100, 1200],
            "packet_count": [2, 3, 2, 4, 40, 42, 44, 45, 3, 2, 50, 55],
            "target_binary": [0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 1, 1],
        }
    )
    frame.iloc[:8].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[8:10].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[10:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(
        json.dumps(
            {
                "dataset_id": "cicids2017",
                "features": ["duration", "flow_bytes_s", "packet_count"],
                "targets": ["target_binary"],
            }
        ),
        encoding="utf-8",
    )


def test_runner_fails_clearly_when_processed_files_are_missing(tmp_path):
    config_path = _write_config(tmp_path, tmp_path / "missing", tmp_path / "runs")
    config = load_experiment_config(config_path)

    try:
        load_processed_splits(config)
    except ProcessedDatasetMissingError as exc:
        assert "Run Phase 4 preprocessing first" in str(exc)
    else:
        raise AssertionError("Expected ProcessedDatasetMissingError")


def test_runner_trains_baselines_and_writes_artifacts(tmp_path):
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_synthetic_splits(processed_dir)
    config = load_experiment_config(_write_config(tmp_path, processed_dir, output_dir))

    run_dir = run_experiment(config)

    assert (run_dir / "metrics.json").exists()
    assert (run_dir / "predictions_test.parquet").exists()
    assert (run_dir / "tables" / "baseline_comparison.csv").exists()
    assert (tmp_path / "experiments" / "metrics" / run_dir.name / "metrics.json").exists()
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert set(metrics["models"]) == set(config.models)
    assert metrics["models"]["isolation_forest"]["status"] == "ok"


def test_cli_run_works_against_temporary_synthetic_splits(tmp_path):
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_synthetic_splits(processed_dir)
    config_path = _write_config(tmp_path, processed_dir, output_dir, models=["majority_classifier"])

    exit_code = cli_main(["run", "--config", str(config_path)])

    assert exit_code == 0
    run_dirs = list(output_dir.iterdir())
    assert len(run_dirs) == 1
    assert (run_dirs[0] / "metrics.json").exists()


def test_cli_summarize_and_compare_work_against_generated_metrics(tmp_path, capsys):
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_synthetic_splits(processed_dir)
    config = load_experiment_config(
        _write_config(tmp_path, processed_dir, output_dir, models=["majority_classifier"])
    )
    run_dir = run_experiment(config)

    assert cli_main(["summarize", "--run-dir", str(run_dir)]) == 0
    summary_output = capsys.readouterr().out
    assert "majority_classifier" in summary_output

    metrics_dir = tmp_path / "experiments" / "metrics"
    assert cli_main(["compare", "--metrics-dir", str(metrics_dir)]) == 0
    compare_output = capsys.readouterr().out
    assert "majority_classifier" in compare_output
