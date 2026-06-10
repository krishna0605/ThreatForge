import json

import pytest

from experiments.config import load_experiment_config, validate_config_payload


def test_config_parser_accepts_network_baseline_config():
    config = load_experiment_config("../experiments/configs/network_baselines_cicids2017.json")

    assert config.experiment_id == "network_baselines_cicids2017"
    assert config.dataset_id == "cicids2017"
    assert config.target == "target_binary"
    assert "random_forest" in config.models


def test_config_parser_accepts_phase_6_params_and_model_stage():
    config = load_experiment_config("../experiments/configs/network_xgboost_cicids2017.json")

    assert config.experiment_id == "network_xgboost_cicids2017"
    assert config.model_stage == "phase_6_improved"
    assert config.params == {"xgboost_classifier": {}}
    assert config.models == ["xgboost_classifier"]


def test_config_parser_rejects_missing_required_fields(tmp_path):
    path = tmp_path / "bad_config.json"
    path.write_text(json.dumps({"experiment_id": "bad"}), encoding="utf-8")

    with pytest.raises(ValueError, match="missing required field"):
        load_experiment_config(path)


def test_config_payload_rejects_empty_model_list():
    errors = validate_config_payload(
        {
            "experiment_id": "x",
            "dataset_id": "cicids2017",
            "task": "network_anomaly_detection",
            "processed_dir": "datasets/processed/cicids2017",
            "output_dir": "experiments/runs",
            "target": "target_binary",
            "models": [],
            "metrics": ["accuracy"],
        }
    )

    assert "models must contain at least one model" in errors
