import pytest
from unittest.mock import MagicMock, patch
from app.services.inference import InferenceService, ModelUnavailableError
from app.services.model_registry import ModelArtifactError, ModelRegistry

class TestInferenceService:

    def setup_method(self):
        InferenceService.reset_model_cache()

    @patch('app.services.inference.joblib.load')
    @patch('app.services.inference.ModelRegistry.ensure_model_available')
    def test_deserializer_is_never_called_before_integrity_verification(
        self, mock_verify, mock_joblib_load
    ):
        mock_verify.side_effect = ModelArtifactError('digest mismatch')
        with pytest.raises(ModelUnavailableError):
            InferenceService.load_model('stego_lr_v1')
        mock_joblib_load.assert_not_called()

    @patch('app.services.inference.package_version', return_value='1.8.0')
    @patch('app.services.inference.ModelRegistry.get_model_info')
    @patch('app.services.inference.ModelRegistry.ensure_model_available')
    @patch('app.services.inference.joblib.load')
    def test_wrong_estimator_class_is_rejected(
        self, mock_joblib_load, mock_verify, mock_info, _mock_package_version
    ):
        mock_verify.return_value = 'verified.joblib'
        mock_info.return_value = {
            'expected_class': 'expected.Estimator',
            'framework': 'scikit-learn',
            'framework_version': '1.8.0',
            'features': ['feature'],
            'version': '1.0.0',
        }
        mock_joblib_load.return_value = MagicMock()
        with pytest.raises(ModelUnavailableError):
            InferenceService.load_model('demo')
        assert 'demo' not in InferenceService._models

    @patch('app.services.inference.package_version', return_value='1.8.0')
    @patch('app.services.inference.ModelRegistry.get_model_info')
    @patch('app.services.inference.ModelRegistry.ensure_model_available')
    @patch('app.services.inference.joblib.load')
    def test_wrong_feature_contract_is_rejected(
        self, mock_joblib_load, mock_verify, mock_info, _mock_package_version
    ):
        model = MagicMock()
        expected_class = f'{model.__class__.__module__}.{model.__class__.__name__}'
        model.n_features_in_ = 2
        mock_verify.return_value = 'verified.joblib'
        mock_info.return_value = {
            'expected_class': expected_class,
            'framework': 'scikit-learn',
            'framework_version': '1.8.0',
            'features': ['only_one_feature'],
            'version': '1.0.0',
        }
        mock_joblib_load.return_value = model
        with pytest.raises(ModelUnavailableError):
            InferenceService.load_model('demo')
        assert 'demo' not in InferenceService._models

    @patch('app.services.inference.ModelRegistry.get_required_models')
    @patch('app.services.inference.InferenceService.load_model')
    def test_readiness_fails_when_any_required_model_is_invalid(
        self, mock_load, mock_required
    ):
        mock_required.return_value = {
            'good': {'version': '1.0.0'},
            'bad': {'version': '2.0.0'},
        }
        mock_load.side_effect = [MagicMock(), ModelUnavailableError('invalid')]
        status = InferenceService.preload_required_models()
        assert status['good']['ready'] is True
        assert status['bad']['ready'] is False

    @pytest.mark.parametrize('contract', [('programs-0', 1237), ('programs-1', 12)])
    def test_tables_that_read_other_values_are_rejected(self, contract):
        info = ModelRegistry.get_model_info('programs')
        wrong = {**info, 'feature_set': contract[0], 'feature_count': contract[1]}
        with patch.object(ModelRegistry, 'get_model_info', return_value=wrong), pytest.raises(ModelUnavailableError):
            InferenceService.load_model('programs')
