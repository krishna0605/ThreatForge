"""Models are only used after every check passed, and a missing one is reported."""
from unittest.mock import patch

import pytest

from app.services.inference import InferenceService, ModelUnavailableError
from app.services.model_registry import ModelArtifactError, ModelRegistry


@pytest.fixture(autouse=True)
def nothing_loaded():
    InferenceService.reset_model_cache()
    yield
    InferenceService.reset_model_cache()


def test_loads_a_model_once():
    first = InferenceService.load_model('programs')
    with patch.object(ModelRegistry, 'verify_model_artifact') as verify:
        assert InferenceService.load_model('programs') is first
    verify.assert_not_called()


@pytest.mark.parametrize('name', ['programs', 'pictures', 'connections'])
def test_a_changed_model_is_never_opened(name):
    with patch.object(ModelRegistry, 'verify_model_artifact', side_effect=ModelArtifactError('digest')), \
            patch('app.services.inference.Forest.load') as load, pytest.raises(ModelUnavailableError):
        InferenceService.load_model(name)
    load.assert_not_called()


@pytest.mark.parametrize('contract', [('programs-0', 1237), ('programs-1', 12)])
def test_a_model_that_reads_other_values_is_rejected(contract):
    wrong = {**ModelRegistry.get_model_info('programs'), 'feature_set': contract[0], 'feature_count': contract[1]}
    with patch.object(ModelRegistry, 'get_model_info', return_value=wrong), pytest.raises(ModelUnavailableError):
        InferenceService.load_model('programs')
    assert InferenceService._models == {}


def test_readiness_names_the_model_that_is_missing():
    verify = ModelRegistry.verify_model_artifact

    def one_is_missing(name):
        if name == 'pictures':
            raise ModelArtifactError('missing')
        return verify(name)

    with patch.object(ModelRegistry, 'verify_model_artifact', side_effect=one_is_missing):
        ready = {name: status['ready'] for name, status in InferenceService.readiness().items()}
    assert ready == {'programs': True, 'pictures': False, 'connections': True}


def test_readiness_without_a_list_of_models(tmp_path, monkeypatch):
    monkeypatch.setattr(ModelRegistry, '_manifest', None)
    monkeypatch.setattr('app.services.model_registry._REGISTRY_PATH', tmp_path / 'missing.json')
    assert InferenceService.readiness() == {'registry': {'ready': False, 'version': None}}
