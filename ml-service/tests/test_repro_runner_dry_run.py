import json
import subprocess
import sys
from pathlib import Path

import pandas as pd


def _write_splits(processed_dir):
    processed_dir.mkdir(parents=True)
    frame = pd.DataFrame({"feature": [1, 2, 3, 4], "target_binary": [0, 0, 1, 1]})
    frame.iloc[:2].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[2:3].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[3:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(json.dumps({"features": ["feature"]}), encoding="utf-8")


def test_repro_runner_dry_run_validates_without_training(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    processed_dir = tmp_path / "processed"
    _write_splits(processed_dir)
    output_dir = tmp_path / "runs"
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "dry_run_fixture",
                "dataset_id": "cicids2017",
                "task": "network_anomaly_detection",
                "processed_dir": str(processed_dir),
                "output_dir": str(output_dir),
                "seed": 42,
                "target": "target_binary",
                "models": ["majority_classifier"],
                "metrics": ["accuracy"],
            }
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, "experiments/run_experiment.py", "--config", str(config_path), "--model", "majority_classifier", "--dry-run"],
        cwd=repo_root,
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0
    assert "Dry run successful" in result.stdout
    assert "experiments.cli run" in result.stdout
    assert not output_dir.exists()
