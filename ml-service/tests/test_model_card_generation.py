import importlib.util
import json
import sys
from pathlib import Path


def _load_repro_module():
    path = Path(__file__).resolve().parents[2] / "experiments" / "run_experiment.py"
    spec = importlib.util.spec_from_file_location("repro_runner_model_card", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_model_card_generation_includes_required_sections_and_skips_failed_models(tmp_path):
    runner = _load_repro_module()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    metrics_payload = {
        "task": "network_anomaly_detection",
        "dataset_id": "cicids2017",
        "models": {
            "ok_model": {
                "status": "ok",
                "accuracy": 1.0,
                "precision": 1.0,
                "recall": 1.0,
                "f1": 1.0,
                "roc_auc": 1.0,
                "pr_auc": 1.0,
                "false_positive_rate": 0.0,
                "false_negative_rate": 0.0,
                "latency_ms_per_sample": 0.1,
                "train_seconds": 0.2,
                "model_stage": "phase_test",
                "hyperparameters": {"a": 1},
            },
            "failed_model": {"status": "failed", "error": "boom"},
        },
    }

    cards = runner.generate_model_cards(run_dir, metrics_payload, {"processed_dir": "datasets/processed/cicids2017", "seed": 42})

    assert len(cards) == 1
    text = cards[0].read_text(encoding="utf-8")
    for section in [
        "## Intended Use",
        "## Not Intended For",
        "## Task",
        "## Dataset",
        "## Training Configuration",
        "## Metrics",
        "## Explainability",
        "## Error Analysis",
        "## Limitations",
        "## Safety Notes",
    ]:
        assert section in text
    assert not (run_dir / "model_cards" / "failed_model.md").exists()
