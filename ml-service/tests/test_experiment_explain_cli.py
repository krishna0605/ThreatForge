import json

import pandas as pd

from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
from experiments.runner import run_experiment


def _write_config(tmp_path, processed_dir, output_dir):
    payload = {
        "experiment_id": "network_explainability_fixture",
        "dataset_id": "cicids2017",
        "task": "network_anomaly_detection",
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "models": ["logistic_regression"],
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


def test_cli_explain_writes_explanation_artifacts(tmp_path):
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_synthetic_splits(processed_dir)
    config = load_experiment_config(_write_config(tmp_path, processed_dir, output_dir))
    run_dir = run_experiment(config)

    exit_code = cli_main(["explain", "--run-dir", str(run_dir), "--model", "logistic_regression", "--sample-count", "2"])

    assert exit_code == 0
    explanations_dir = run_dir / "explanations"
    assert (explanations_dir / "explanation_summary.json").exists()
    assert (explanations_dir / "explanation_quality.json").exists()
    samples = list((explanations_dir / "samples").glob("logistic_regression_test-*.json"))
    assert len(samples) == 2
    payload = json.loads(samples[0].read_text(encoding="utf-8"))
    assert payload["model"] == "logistic_regression"
    assert payload["top_features"]
    assert (explanations_dir / "plots").exists()
