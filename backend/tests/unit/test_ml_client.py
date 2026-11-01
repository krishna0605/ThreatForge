"""The ML client gives an answer, or says in plain words why there is none."""
import pytest
import requests
import responses

from app.services import ml_client as module
from app.services.scan_checks import CheckFailed

URL = 'http://ml-test:7860'


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(module, 'RETRY_PAUSE_SECONDS', 0)
    monkeypatch.setenv('ML_API_KEY', 'test-key')
    return module.MLClient(base_url=f'{URL}/')


@pytest.fixture
def sample(tmp_path):
    path = tmp_path / 'private-name.exe'
    path.write_bytes(b'MZ' + b'\x00' * 100)
    return str(path)


@pytest.mark.parametrize("method,path", [
    ('predict_file', '/predict'),
    ('analyze_image', '/analyze/stego'),
    ('analyze_capture', '/analyze/network'),
])
@responses.activate
def test_sends_the_file_and_returns_the_answer(client, sample, method, path):
    responses.add(responses.POST, URL + path, json={'score': 85})

    assert getattr(client, method)(sample, 'sample.exe') == {'score': 85}

    request = responses.calls[0].request
    assert request.headers['X-API-Key'] == 'test-key'
    assert b'filename="sample.exe"' in request.body
    assert b'private-name' not in request.body


@pytest.mark.parametrize("status,can_retry,words", [
    (400, False, 'does not accept'),
    (422, False, 'empty or damaged'),
    (401, True, 'refused'),
    (403, True, 'refused'),
    (413, False, 'too large'),
    (429, True, 'busy'),
    (500, True, 'could not finish'),
])
@responses.activate
def test_refusals_are_not_sent_twice(client, sample, status, can_retry, words):
    responses.add(responses.POST, f'{URL}/predict', json={'error': 'internal detail'}, status=status)

    with pytest.raises(CheckFailed, match=words) as failure:
        client.predict_file(sample)

    assert failure.value.can_retry is can_retry
    assert 'internal detail' not in failure.value.reason
    assert len(responses.calls) == 1


@responses.activate
def test_a_service_that_wakes_up_gets_a_second_try(client, sample):
    responses.add(responses.POST, f'{URL}/predict', status=503)
    responses.add(responses.POST, f'{URL}/predict', json={'score': 5})
    assert client.predict_file(sample) == {'score': 5}


@responses.activate
def test_a_service_that_stays_asleep(client, sample):
    responses.add(responses.POST, f'{URL}/predict', status=503)
    with pytest.raises(CheckFailed, match='not ready'):
        client.predict_file(sample)
    assert len(responses.calls) == 2


@pytest.mark.parametrize("error,tries,words", [
    (requests.exceptions.ConnectionError('refused'), 2, 'could not be reached'),
    (requests.exceptions.ReadTimeout('slow'), 1, 'too long'),
])
@responses.activate
def test_no_connection(client, sample, error, tries, words):
    responses.add(responses.POST, f'{URL}/predict', body=error)
    with pytest.raises(CheckFailed, match=words):
        client.predict_file(sample)
    assert len(responses.calls) == tries


@pytest.mark.parametrize("body", ['not json', '[]', '{"error": "Analysis failed"}'])
@responses.activate
def test_unreadable_answers(client, sample, body):
    responses.add(responses.POST, f'{URL}/predict', body=body, status=200)
    with pytest.raises(CheckFailed):
        client.predict_file(sample)


def test_missing_file(client):
    with pytest.raises(CheckFailed) as failure:
        client.predict_file('/nonexistent/file.bin')
    assert failure.value.can_retry is False


@pytest.mark.parametrize("status,healthy", [(200, True), (503, False)])
@responses.activate
def test_health(client, status, healthy):
    responses.add(responses.GET, f'{URL}/health', status=status)
    assert client.health_check() is healthy


@responses.activate
def test_health_without_a_connection(client):
    assert client.health_check() is False
