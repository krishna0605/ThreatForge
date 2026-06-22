import json

from app.core.config import settings


def _headers():
    return {settings.API_KEY_NAME: settings.ML_API_KEY}


def test_research_models_returns_runtime_registry(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    response = client.get("/research/models?source=runtime", headers=_headers())
    assert response.status_code == 200
    payload = response.json()
    names = {model["model_name"] for model in payload["runtime_models"]}
    assert "malware_rf_v1" in names
    assert payload["research_models"] == []


def test_research_models_returns_research_artifacts(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    metrics_dir = tmp_path / "experiments" / "metrics" / "run_002"
    metrics_dir.mkdir(parents=True)
    (metrics_dir / "metrics.json").write_text(json.dumps({
        "experiment_id": "stego_xgboost_generated_lsb",
        "dataset_id": "generated_lsb_stego",
        "task": "steganography_detection",
        "created_at": "2026-06-08T00:00:00Z",
        "models": {
            "xgboost_classifier": {
                "status": "ok",
                "model_family": "improved",
                "model_stage": "phase_6_improved",
                "accuracy": 0.8,
                "f1": 0.81,
                "roc_auc": 0.88,
            }
        },
    }), encoding="utf-8")

    response = client.get("/research/models?source=research&task=steganography_detection", headers=_headers())
    assert response.status_code == 200
    payload = response.json()
    assert payload["runtime_models"] == []
    assert payload["research_models"][0]["dataset_id"] == "generated_lsb_stego"
    assert payload["research_models"][0]["metrics_summary"]["f1"] == 0.81


def test_research_models_rejects_invalid_source(client):
    response = client.get("/research/models?source=invalid", headers=_headers())
    assert response.status_code == 422
