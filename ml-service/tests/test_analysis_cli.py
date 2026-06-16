import json

import pandas as pd

from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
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


def _write_config(tmp_path, processed_dir, output_dir):
    payload = {
        "experiment_id": "phase8_analysis_fixture",
        "dataset_id": "cicids2017",
        "task": "network_anomaly_detection",
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "models": ["logistic_regression"],
        "metrics": METRICS,
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_splits(processed_dir):
    processed_dir.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "duration": [1, 2, 3, 4, 50, 60, 70, 80, 5, 6, 90, 100],
            "flow_bytes_s": [10, 12, 11, 13, 900, 950, 990, 1000, 14, 15, 1100, 1200],
            "packet_count": [2, 3, 2, 4, 40, 42, 44, 45, 3, 2, 50, 55],
            "target_binary": [0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 1, 1],
            "target_multiclass": ["benign", "benign", "benign", "benign", "dos", "dos", "probe", "probe", "benign", "benign", "dos", "probe"],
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
                "targets": ["target_binary", "target_multiclass"],
                "leakage_warnings": ["fixture warning"],
            }
        ),
        encoding="utf-8",
    )


def test_analysis_cli_writes_required_tables_summary_and_plots(tmp_path):
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    run_dir = run_experiment(load_experiment_config(_write_config(tmp_path, processed_dir, output_dir)))

    exit_code = cli_main(["analyze", "--run-dir", str(run_dir), "--model", "logistic_regression"])

    assert exit_code == 0
    analysis_dir = run_dir / "analysis" / "logistic_regression"
    assert (analysis_dir / "analysis_summary.json").exists()
    for name in [
        "dataset_summary.csv",
        "binary_metrics.csv",
        "multiclass_metrics.csv",
        "soc_metrics.csv",
        "threshold_tradeoffs.csv",
        "false_positives.csv",
        "false_negatives.csv",
        "high_confidence_errors.csv",
        "class_confusion.csv",
        "top_features.csv",
        "case_studies.csv",
    ]:
        assert (analysis_dir / "tables" / name).exists()
    assert (analysis_dir / "plots" / "confusion_matrix_normalized.png").exists()
    summary = json.loads((analysis_dir / "analysis_summary.json").read_text(encoding="utf-8"))
    assert summary["model"] == "logistic_regression"
    assert summary["explanations_available"] is False
