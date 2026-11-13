"""Tests for POST /predict: rating Windows programs."""
import os

import pytest

from app.ml.scale import label_of
from app.services.inference import InferenceService, ModelUnavailableError
from app.services.model_registry import ModelRegistry
from tests.samples import program


@pytest.fixture
def predict(authorized_client):
    return lambda data, name='tool.exe': authorized_client.post('/predict', files={'file': (name, data)})


def test_rates_a_program(predict):
    answer = predict(program())
    assert answer.status_code == 200
    result = answer.json()
    assert 0 <= result['score'] <= 100
    assert result['label'] == label_of(result['score'])
    assert result['model_version'] == ModelRegistry.get_model_info('programs')['version']
    assert result['features'] == {'size': len(program()), 'sections': 2, 'libraries': 1, 'functions': 2, 'signed': False}


@pytest.mark.parametrize('data', [b'', b'just text', b'MZ' + os.urandom(1024)])
def test_refuses_files_that_are_not_programs(predict, data):
    assert predict(data).status_code == 422


def test_needs_a_file_of_an_allowed_size(authorized_client, oversized_file):
    assert authorized_client.post('/predict').status_code == 422
    with open(oversized_file, 'rb') as file:
        assert authorized_client.post('/predict', files={'file': file}).status_code == 413


def test_says_when_the_model_is_missing(predict, monkeypatch):
    def missing(_name):
        raise ModelUnavailableError('unavailable')
    monkeypatch.setattr(InferenceService, 'load_model', missing)
    answer = predict(program())
    assert answer.status_code == 503
    assert answer.json()['detail']['code'] == 'model_unavailable'
