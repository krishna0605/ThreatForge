import json

import pandas as pd

from experiments.analysis.loader import AnalysisArtifactError, load_analysis_context
from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
from experiments.runner import run_experiment


def test_analysis_loader_fails_clearly_when_predictions_are_missing(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "metrics.json").write_text(json.dumps({"models": {"model": {"status": "ok"}}}), encoding="utf-8")
    (run_dir / "run_metadata.json").write_text(json.dumps({"processed_dir": str(tmp_path / "processed")}), encoding="utf-8")

    try:
        load_analysis_context(run_dir, "model")
    except AnalysisArtifactError as exc:
        assert "predictions_test.parquet" in str(exc)
    else:
        raise AssertionError("Expected AnalysisArtifactError")


def test_analysis_cli_treats_missing_explanations_as_non_fatal(tmp_path):
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    frame = pd.DataFrame(
        {
            "duration": [1, 2, 50, 60, 3, 70],
            "bytes": [10, 12, 900, 950, 11, 1000],
            "target_binary": [0, 0, 1, 1, 0, 1],
        }
    )
    frame.iloc[:4].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[4:5].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[4:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(
        json.dumps({"features": ["duration", "bytes"], "targets": ["target_binary"]}),
        encoding="utf-8",
    )
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "missing_explanations_fixture",
                "dataset_id": "cicids2017",
                "task": "network_anomaly_detection",
                "processed_dir": str(processed_dir),
                "output_dir": str(tmp_path / "runs"),
                "seed": 42,
                "target": "target_binary",
                "models": ["majority_classifier"],
                "metrics": ["accuracy"],
            }
        ),
        encoding="utf-8",
    )
    run_dir = run_experiment(load_experiment_config(config_path))

    assert cli_main(["analyze", "--run-dir", str(run_dir), "--model", "majority_classifier"]) == 0
    summary = json.loads((run_dir / "analysis" / "majority_classifier" / "analysis_summary.json").read_text(encoding="utf-8"))
    assert summary["explanations_available"] is False
    assert any("Explanations were not available" in item for item in summary["limitations"])
