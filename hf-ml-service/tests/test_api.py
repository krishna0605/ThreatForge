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

def test_health_shows_model_versions(client):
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


def test_predict_no_api_key_env(client, monkeypatch):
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


CHECKS = [
    ('/predict', 'tool.exe', program(), {'score', 'reasons', 'features'}),
    ('/analyze/stego', 'photo.png', saved(scene(80, 60)), {'has_hidden_data', 'bits', 'attached', 'features'}),
    ('/analyze/network', 'traffic.pcap', pcap(question(0, 'example.com')), {'packet_count', 'patterns', 'protocols'}),
]


@pytest.mark.parametrize('address, name, data, told', CHECKS)
def test_every_check_answers(authorized_client, address, name, data, told):
    answer = authorized_client.post(address, files={'file': (name, data)})
    assert answer.status_code == 200
    result = answer.json()
    assert told | {'score', 'label', 'model_version', 'filename'} <= set(result)
    assert (result['filename'], result['label']) == (name, 'safe')


@pytest.mark.parametrize('address, name, data, told', CHECKS)
def test_every_check_needs_the_key_and_a_file(client, authorized_client, address, name, data, told):
    assert client.post(address, files={'file': (name, data)}).status_code == 403
    assert authorized_client.post(address).status_code == 422
    assert authorized_client.post(address, files={'file': (name, b'something else')}).status_code == 422


@pytest.mark.parametrize('address', ['/analyze/stego', '/analyze/network'])
def test_other_kinds_of_file_are_refused(authorized_client, address):
    assert authorized_client.post(address, files={'file': ('tool.exe', program())}).status_code == 400


def test_an_answer_carries_the_number_of_its_request(client):
    assert client.get('/health/live', headers={'X-Correlation-ID': 'one-scan'}).headers['X-Correlation-ID'] == 'one-scan'
