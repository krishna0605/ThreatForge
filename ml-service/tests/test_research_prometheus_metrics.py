from prometheus_client import REGISTRY, generate_latest

from app.core.config import settings


def _headers():
    return {settings.API_KEY_NAME: settings.ML_API_KEY}


def test_research_prometheus_metrics_are_registered(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    response = client.get("/research/metrics", headers=_headers())
    assert response.status_code == 200

    output = generate_latest(REGISTRY).decode("utf-8")
    assert "ml_explanation_duration_seconds" in output
    assert "ml_explanation_total" in output
    assert "ml_research_api_total" in output
    assert "ml_model_load_status" in output


def test_runtime_explanation_metrics_increment(authorized_client, sample_text):
    with open(sample_text, "rb") as handle:
        response = authorized_client.post(
            "/predict?research_mode=true",
            files={"file": ("sample.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    output = generate_latest(REGISTRY).decode("utf-8")
    assert 'ml_explanation_total{mode="runtime_predict",model="malware_rf_v1",status="ok"}' in output
