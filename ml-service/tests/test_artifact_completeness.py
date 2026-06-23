import importlib.util
import sys
from pathlib import Path

import pytest


def _load_repro_module():
    path = Path(__file__).resolve().parents[2] / "experiments" / "run_experiment.py"
    spec = importlib.util.spec_from_file_location("repro_runner_artifacts", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_artifact_completeness_reports_missing_outputs(tmp_path):
    runner = _load_repro_module()
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    with pytest.raises(FileNotFoundError, match="Run artifact validation failed"):
        runner.validate_run_artifacts(run_dir, "model")


def test_artifact_completeness_passes_for_complete_synthetic_run(tmp_path):
    runner = _load_repro_module()
    run_dir = tmp_path / "run"
    for path in [
        "models",
        "tables",
        "plots",
        "model_cards",
        "explanations",
        "analysis/model",
    ]:
        (run_dir / path).mkdir(parents=True, exist_ok=True)
    for file_name in ["config.json", "run_metadata.json", "metrics.json", "predictions_test.parquet", "reproducibility_manifest.json", "command_log.txt", "environment_snapshot.json", "notes.md"]:
        (run_dir / file_name).write_text("x", encoding="utf-8")
    for file_name in [
        "models/model.joblib",
        "tables/model_comparison.csv",
        "plots/confusion_matrix_model.png",
        "model_cards/model.md",
        "explanations/explanation_summary.json",
        "analysis/model/analysis_summary.json",
    ]:
        (run_dir / file_name).write_text("x", encoding="utf-8")

    runner.validate_run_artifacts(run_dir, "model", expect_explain=True, expect_analyze=True)
