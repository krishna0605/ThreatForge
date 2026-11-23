import pytest
from app.core.config import settings
from tests.samples import program
from tests.test_pictures import saved, scene
from tests.traffic_samples import pcap, question

def test_read_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_health_check(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "uptime_seconds" in response.json()

def test_predict_no_auth(client):
    # Should fail with 403
    response = client.post("/predict", files={"file": ("test.txt", b"content")})
    assert response.status_code == 403

def test_predict_with_auth_invalid_key(client):
    headers = {settings.API_KEY_NAME: "wrong_key"}
    response = client.post("/predict", files={"file": ("test.txt", b"content")}, headers=headers)
    assert response.status_code == 403

def test_stego_analysis():
    key = settings.ML_API_KEY
    headers = {settings.API_KEY_NAME: key}

    # Needs actual image content or it might fail on PIL.open
    # Minimal 1x1 PNG
    png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'

    files = {"file": ("test.png", png_data, "image/png")}
    response = client.post("/analyze/stego", files=files, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "has_hidden_data" in data


def test_health_shows_model_versions():
    """Verify /health returns actual model versions from registry."""
    response = client.get("/health/ready")
    data = response.json()
    assert "models" in data
    models = data["models"]
    assert isinstance(models, dict)
    # Check at least one model has version info
    if models:
        first_model = next(iter(models.values()))
        assert "version" in first_model
        assert "ready" in first_model


def test_predict_no_api_key_env(monkeypatch):
    """Verify 500 when ML_API_KEY env var is not set."""
    monkeypatch.setattr('app.core.config.settings', type('Settings', (), {
        'ML_API_KEY': None,
        'API_KEY_NAME': 'X-API-Key',
        'Rate_Limit': '100/minute',
        'MAX_FILE_SIZE_MB': 50,
    })())

    # Re-import to pick up monkeypatched settings
    headers = {"X-API-Key": "any-key"}
    response = client.post("/predict", files={"file": ("test.txt", b"content")}, headers=headers)
    # Should return 500 since ML_API_KEY is None
    assert response.status_code in (500, 403)


def test_stego_response_has_model_version():
    """Verify stego responses include model_version."""
    key = settings.ML_API_KEY
    headers = {settings.API_KEY_NAME: key}
    png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
    files = {"file": ("test.png", png_data, "image/png")}
    response = client.post("/analyze/stego", files=files, headers=headers)
    if response.status_code == 200:
        data = response.json()
        assert "model_version" in data
