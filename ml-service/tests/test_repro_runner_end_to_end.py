import json
import subprocess
import sys
from pathlib import Path

import pandas as pd


def _write_splits(processed_dir):
    processed_dir.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "duration": [1, 2, 3, 4, 50, 60, 70, 80, 5, 6, 90, 100],
            "bytes": [10, 12, 11, 13, 900, 950, 990, 1000, 14, 15, 1100, 1200],
            "target_binary": [0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 1, 1],
        }
    )
    frame.iloc[:8].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[8:10].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[10:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(json.dumps({"features": ["duration", "bytes"]}), encoding="utf-8")


def test_repro_runner_end_to_end_writes_manifest_notes_and_model_card(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "repro_e2e_fixture",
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
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            "experiments/run_experiment.py",
            "--config",
            str(config_path),
            "--model",
            "logistic_regression",
            "--analyze",
        ],
        cwd=repo_root,
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    run_dirs = [path for path in output_dir.iterdir() if path.is_dir()]
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]
    assert (run_dir / "reproducibility_manifest.json").exists()
    assert (run_dir / "environment_snapshot.json").exists()
    assert (run_dir / "command_log.txt").exists()
    assert (run_dir / "notes.md").exists()
    assert (run_dir / "model_cards" / "logistic_regression.md").exists()
    assert (run_dir / "analysis" / "logistic_regression" / "analysis_summary.json").exists()
