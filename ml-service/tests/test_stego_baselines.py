import json

import pandas as pd

from experiments.cli import main as cli_main
from experiments.config import load_experiment_config
from experiments.models.baseline_factory import build_model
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


def _write_splits(processed_dir, include_pixels=False):
    processed_dir.mkdir(parents=True)
    rows = []
    for index in range(36):
        target = index % 2
        row = {
            "lsb_ratio": 0.43 if target == 0 else 0.50,
            "lsb_ones_ratio_deviation": 0.08 if target == 0 else 0.005,
            "chi_square": 20 + target * 150 + index,
            "histogram_bin_0": 10 + target * 20,
            "histogram_bin_1": 5 + target * 12,
            "target_binary": target,
        }
        if include_pixels:
            row.update({"pixel_0": target, "pixel_1": 1 - target, "pixel_2": target * 0.5})
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.iloc[:24].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[24:30].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[30:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(
        json.dumps(
            {
                "dataset_id": "generated_lsb_stego",
                "features": [column for column in frame.columns if column != "target_binary"],
                "targets": ["target_binary"],
            }
        ),
        encoding="utf-8",
    )


def _write_config(tmp_path, processed_dir, output_dir, models):
    payload = {
        "experiment_id": "stego_test",
        "dataset_id": "generated_lsb_stego",
        "task": "steganography_detection",
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "model_stage": "phase_5_baseline",
        "models": models,
        "params": {},
        "metrics": METRICS,
    }
    path = tmp_path / "stego_config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_lsb_and_chi_square_heuristics_predict_binary_labels():
    x = pd.DataFrame(
        {
            "lsb_ratio": [0.42, 0.50],
            "lsb_ones_ratio_deviation": [0.08, 0.002],
            "chi_square": [10, 200],
        }
    )
    y = pd.Series([0, 1])
    for model_name in ("lsb_heuristic_baseline", "chi_square_heuristic_baseline"):
        model = build_model(model_name, seed=42)
        model.fit(x, y)
        assert set(model.predict(x)).issubset({0, 1})


def test_stego_baseline_config_runs_all_models(tmp_path):
    processed_dir = tmp_path / "processed" / "generated_lsb_stego"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    config = load_experiment_config(
        _write_config(
            tmp_path,
            processed_dir,
            output_dir,
            ["lsb_heuristic_baseline", "chi_square_heuristic_baseline", "histogram_random_forest"],
        )
    )

    run_dir = run_experiment(config)

    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert set(metrics["models"]) == set(config.models)
    assert all(model_metrics["status"] == "ok" for model_metrics in metrics["models"].values())


def test_stego_statistical_ensemble_runs_on_synthetic_features(tmp_path):
    processed_dir = tmp_path / "processed" / "generated_lsb_stego"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    config = load_experiment_config(
        _write_config(tmp_path, processed_dir, output_dir, ["stego_statistical_ensemble"])
    )
    config = config.__class__(**{**config.__dict__, "model_stage": "phase_6_improved"})

    run_dir = run_experiment(config)

    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["models"]["stego_statistical_ensemble"]["status"] == "ok"


def test_small_cnn_fails_clearly_when_tensor_features_are_missing(tmp_path):
    processed_dir = tmp_path / "processed" / "generated_lsb_stego"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir, include_pixels=False)
    config = load_experiment_config(_write_config(tmp_path, processed_dir, output_dir, ["stego_small_cnn"]))

    run_dir = run_experiment(config)

    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["models"]["stego_small_cnn"]["status"] == "failed"
    assert "pixel_*" in metrics["models"]["stego_small_cnn"]["error"]


def test_public_stego_baseline_config_parses():
    config = load_experiment_config("../experiments/configs/stego_baselines_generated_lsb.json")

    assert "lsb_heuristic_baseline" in config.models
    assert "histogram_random_forest" in config.models


def test_cli_runs_synthetic_stego_baseline_config(tmp_path):
    processed_dir = tmp_path / "processed" / "generated_lsb_stego"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    config_path = _write_config(tmp_path, processed_dir, output_dir, ["histogram_random_forest"])

    assert cli_main(["run", "--config", str(config_path)]) == 0
