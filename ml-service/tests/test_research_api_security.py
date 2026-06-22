from app.core.config import settings


def test_research_metrics_requires_api_key(client):
    client.headers = {}
    response = client.get("/research/metrics", headers={})
    assert response.status_code == 403


def test_research_models_requires_api_key(client):
    client.headers = {}
    response = client.get("/research/models", headers={})
    assert response.status_code == 403


def test_research_explain_requires_api_key(client):
    client.headers = {}
    response = client.post("/research/explain", json={"run_dir": "experiments/runs/run", "model": "model"}, headers={})
    assert response.status_code == 403


def test_research_endpoint_rejects_invalid_api_key(client):
    client.headers = {}
    response = client.get("/research/metrics", headers={settings.API_KEY_NAME: "wrong"})
    assert response.status_code == 403
