import json

from app.core.config import settings


def _headers():
    return {settings.API_KEY_NAME: settings.ML_API_KEY}


def _write_metrics(root, run_id="run_001", model_name="xgboost_classifier"):
    metrics_dir = root / "experiments" / "metrics" / run_id
    metrics_dir.mkdir(parents=True)
    payload = {
        "experiment_id": "network_xgboost_cicids2017",
        "dataset_id": "cicids2017",
        "task": "network_anomaly_detection",
        "created_at": "2026-06-08T00:00:00Z",
        "models": {
            model_name: {
                "status": "ok",
                "model_family": "improved",
                "model_stage": "phase_6_improved",
                "accuracy": 0.9,
                "precision": 0.8,
                "recall": 0.7,
                "f1": 0.75,
                "roc_auc": 0.95,
                "pr_auc": 0.9,
                "false_positive_rate": 0.1,
                "false_negative_rate": 0.2,
                "latency_ms_per_sample": 1.25,
            }
        },
    }
    (metrics_dir / "metrics.json").write_text(json.dumps(payload), encoding="utf-8")


def test_research_metrics_empty_state(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    response = client.get("/research/metrics", headers=_headers())
    assert response.status_code == 200
    payload = response.json()
    assert payload["metrics"] == []
    assert payload["artifact_status"]["metrics_available"] is False


def test_research_metrics_normalizes_artifact_rows(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    _write_metrics(tmp_path)
    response = client.get("/research/metrics?dataset_id=cicids2017&model=xgboost_classifier", headers=_headers())
    assert response.status_code == 200
    rows = response.json()["metrics"]
    assert len(rows) == 1
    row = rows[0]
    assert row["run_id"] == "run_001"
    assert row["dataset_id"] == "cicids2017"
    assert row["model_name"] == "xgboost_classifier"
    assert row["accuracy"] == 0.9
    assert ":\\" not in row["metrics_path"]


def test_research_metrics_filters_by_stage(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    _write_metrics(tmp_path)
    response = client.get("/research/metrics?stage=phase_5_baseline", headers=_headers())
    assert response.status_code == 200
    assert response.json()["metrics"] == []
