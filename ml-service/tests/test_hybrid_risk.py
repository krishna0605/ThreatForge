import json

import numpy as np
import pandas as pd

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


def _malware_frame():
    rows = []
    for index in range(40):
        target = index % 2
        rows.append(
            {
                "entropy": 4.0 + target * 3.0 + index * 0.01,
                "rule_match_score": 0.1 + target * 0.8,
                "severity_context": 0.2 + target * 0.7,
                "anomaly_score": 0.1 + target * 0.6,
                "threat_intel_score": target * 0.9,
                "target_binary": target,
            }
        )
    return pd.DataFrame(rows)


def _write_splits(processed_dir):
    processed_dir.mkdir(parents=True)
    frame = _malware_frame()
    frame.iloc[:28].to_parquet(processed_dir / "train.parquet", index=False)
    frame.iloc[28:34].to_parquet(processed_dir / "val.parquet", index=False)
    frame.iloc[34:].to_parquet(processed_dir / "test.parquet", index=False)
    (processed_dir / "metadata.json").write_text(
        json.dumps(
            {
                "dataset_id": "ember",
                "features": [column for column in frame.columns if column != "target_binary"],
                "targets": ["target_binary"],
            }
        ),
        encoding="utf-8",
    )


def _write_config(tmp_path, processed_dir, output_dir):
    payload = {
        "experiment_id": "hybrid_yara_ml_test",
        "dataset_id": "ember",
        "task": "malware_feature_classification",
        "processed_dir": str(processed_dir),
        "output_dir": str(output_dir),
        "seed": 42,
        "target": "target_binary",
        "model_stage": "phase_6_improved",
        "models": ["hybrid_yara_ml_risk"],
        "params": {"hybrid_yara_ml_risk": {"n_estimators": 5, "max_depth": 2}},
        "metrics": METRICS,
    }
    path = tmp_path / "hybrid_config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_hybrid_yara_ml_risk_applies_required_formula():
    frame = _malware_frame()
    x = frame.drop(columns=["target_binary"])
    y = frame["target_binary"]
    model = build_model("hybrid_yara_ml_risk", seed=42, params={"n_estimators": 5, "max_depth": 2})
    model.fit(x, y)

    components = model.estimator.risk_components(x.iloc[:4])
    expected = (
        0.40 * components["model_confidence"]
        + 0.25 * components["rule_match_score"]
        + 0.20 * components["severity_context"]
        + 0.10 * components["anomaly_score"]
        + 0.05 * components["threat_intel_score"]
    )

    assert np.allclose(components["risk_score"], expected)


def test_hybrid_runner_writes_component_predictions_and_metadata(tmp_path):
    processed_dir = tmp_path / "processed" / "ember"
    output_dir = tmp_path / "runs"
    _write_splits(processed_dir)
    config = load_experiment_config(_write_config(tmp_path, processed_dir, output_dir))

    run_dir = run_experiment(config)

    predictions = pd.read_parquet(run_dir / "predictions_test.parquet")
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert "hybrid_yara_ml_risk_risk_score" in predictions.columns
    assert metrics["models"]["hybrid_yara_ml_risk"]["status"] == "ok"
    assert "risk_formula" in metrics["models"]["hybrid_yara_ml_risk"]["model_metadata"]
