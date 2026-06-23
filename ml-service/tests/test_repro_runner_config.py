import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _load_repro_module():
    path = Path(__file__).resolve().parents[2] / "experiments" / "run_experiment.py"
    spec = importlib.util.spec_from_file_location("repro_runner", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repro_runner_validates_task_dataset_and_model_overrides():
    runner = _load_repro_module()
    config = {"task": "network_anomaly_detection", "dataset_id": "cicids2017", "models": ["xgboost_classifier"]}

    runner.validate_config_overrides(config, "network_anomaly_detection", "cicids2017", "xgboost_classifier")

    with pytest.raises(ValueError, match="does not match config task"):
        runner.validate_config_overrides(config, "wrong_task", None, None)
    with pytest.raises(ValueError, match="does not match config dataset_id"):
        runner.validate_config_overrides(config, None, "wrong_dataset", None)
    with pytest.raises(ValueError, match="is not present in config models"):
        runner.validate_config_overrides(config, None, None, "missing_model")


def test_repro_runner_seed_and_output_dir_overrides_create_resolved_config(tmp_path):
    runner = _load_repro_module()
    repo_root = tmp_path
    (repo_root / "experiments" / "runs").mkdir(parents=True)
    config_path = repo_root / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "fixture",
                "dataset_id": "cicids2017",
                "task": "network_anomaly_detection",
                "processed_dir": "datasets/processed/cicids2017",
                "output_dir": "experiments/runs",
                "seed": 1,
                "target": "target_binary",
                "models": ["xgboost_classifier"],
                "metrics": ["accuracy"],
            }
        ),
        encoding="utf-8",
    )

    path, resolved = runner.write_resolved_config(repo_root, config_path, json.loads(config_path.read_text()), 42, "custom/runs")

    assert path.exists()
    assert resolved["seed"] == 42
    assert resolved["output_dir"] == "custom/runs"
