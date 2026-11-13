import joblib
from importlib.metadata import PackageNotFoundError, version as package_version
import numpy as np
import time
import structlog
from typing import Dict, Any

from app.core.metrics import INFERENCE_LATENCY, INFERENCE_TOTAL, MODEL_LOAD_TOTAL
from app.features.image_features import ImageFeatureExtractor
from app.features.network_features import NetworkFeatureExtractor
from app.ml.forest import Forest
from app.services import programs
from app.services.model_registry import TABLES, ModelRegistry, ModelRegistryError

logger = structlog.get_logger(__name__)


class ModelUnavailableError(RuntimeError):
    """Raised when a required, verified model cannot be loaded."""


class InferenceService:
    _models = {}
    _load_errors = {}

    @classmethod
    def load_model(cls, model_name: str):
        if model_name in cls._models:
            return cls._models[model_name]

        try:
            model_path = ModelRegistry.ensure_model_available(model_name)
            model_info = ModelRegistry.get_model_info(model_name)

            model = cls._open_tables(model_path, model_info) if model_info.get('format') == TABLES \
                else cls._open_estimator(model_path, model_info)

            cls._models[model_name] = model
            cls._load_errors.pop(model_name, None)
            MODEL_LOAD_TOTAL.labels(model=model_name, status="success").inc()
            logger.info(
                "model_loaded",
                model_name=model_name,
                model_version=model_info.get('version'),
            )
            return model
        except Exception as exc:
            cls._load_errors[model_name] = type(exc).__name__
            MODEL_LOAD_TOTAL.labels(model=model_name, status="error").inc()
            logger.error(
                "model_load_failed",
                model_name=model_name,
                error_type=type(exc).__name__,
            )
            raise ModelUnavailableError('Required model is unavailable') from exc

    @staticmethod
    def _open_tables(model_path, model_info) -> Forest:
        model = Forest.load(model_path)
        if (model.feature_set, model.features) != (model_info['feature_set'], model_info['feature_count']):
            raise ModelUnavailableError('The model reads other values than the manifest says')
        return model

    @staticmethod
    def _open_estimator(model_path, model_info):
        try:
            installed_version = package_version(model_info['framework'])
        except PackageNotFoundError as exc:
            raise ModelUnavailableError('Required model framework is not installed') from exc
        if installed_version != model_info['framework_version']:
            raise ModelUnavailableError('Model framework version does not match the manifest')

        model = joblib.load(model_path)
        actual_class = f'{model.__class__.__module__}.{model.__class__.__name__}'
        if actual_class != model_info.get('expected_class'):
            raise ModelUnavailableError('Loaded model class does not match the manifest')

        actual_features = getattr(model, 'n_features_in_', None)
        if actual_features is not None and int(actual_features) != len(model_info.get('features', [])):
            raise ModelUnavailableError('Loaded model feature count does not match the manifest')
        return model

    @classmethod
    def preload_required_models(cls):
        """Verify and load every required model, returning safe readiness metadata."""
        status = {}
        try:
            required_models = ModelRegistry.get_required_models()
        except ModelRegistryError as exc:
            logger.error('model_preload_failed', error_type=type(exc).__name__)
            return {'registry': {'ready': False, 'version': None}}

        for model_name, model_info in required_models.items():
            try:
                cls.load_model(model_name)
                status[model_name] = {
                    'ready': True,
                    'version': model_info.get('version'),
                }
            except ModelUnavailableError:
                status[model_name] = {
                    'ready': False,
                    'version': model_info.get('version'),
                }
        return status

    @classmethod
    def readiness(cls):
        """Return safe model readiness metadata without artifact paths or digests."""
        return cls.preload_required_models()

    @classmethod
    def reset_model_cache(cls):
        """Clear loaded model state for controlled tests and worker initialization."""
        cls._models = {}
        cls._load_errors = {}

    @staticmethod
    def analyze_program(data: bytes, filename: str) -> Dict[str, Any]:
        started = time.perf_counter()
        model = InferenceService.load_model(programs.MODEL)
        info = ModelRegistry.get_model_info(programs.MODEL)
        result = programs.rate_program(data, model, info['limits'])
        if 'error' in result:
            return result
        duration = time.perf_counter() - started
        INFERENCE_LATENCY.labels(model='programs', status='ok').observe(duration)
        INFERENCE_TOTAL.labels(model='programs', result=result['label']).inc()
        logger.info('program_rated', score=result['score'], label=result['label'], duration_ms=round(duration * 1000, 1))
        return {'filename': filename, 'model_version': info['version'], **result}

    @staticmethod
    def analyze_steganography(data: bytes, original_filename: str) -> Dict[str, Any]:
        start_time = time.time()
        features = ImageFeatureExtractor.extract(data)

        if features.get('error'):
            return {"error": features['error']}

        # ML Prediction
        model = InferenceService.load_model('stego_lr_v1')
        model_info = ModelRegistry.get_model_info('stego_lr_v1')

        lsb_var = features.get('lsb_variance', 0)
        chi_sq = features.get('chi_square', 0)
        ones_dev = abs(features.get('lsb_ones_ratio', 0.5) - 0.5)
        suspicion = features.get('lsb_suspicion_score', 0)

        input_feats = np.array([[lsb_var, chi_sq, ones_dev, suspicion]])
        try:
            proba = model.predict_proba(input_feats)[0][1]
            _ml_score = proba
        except Exception as exc:
            logger.error("inference_failed", model_name="stego_lr_v1", error_type=type(exc).__name__)
            raise ModelUnavailableError("Required model inference failed") from exc

        # Heuristics
        confidence = 0.0
        method = "none"
        indicators = []

        chi_square = features.get('chi_square', 0)
        lsb_variance = features.get('lsb_variance', 0)
        ones_ratio = features.get('lsb_ones_ratio', 0.5)

        if abs(ones_ratio - 0.5) < 0.005:
            confidence += 0.3
            indicators.append(f'LSB ratio near 0.5 ({ones_ratio:.4f})')
            method = "LSB"

        if chi_square > 100:
            confidence += 0.3
            indicators.append(f'High chi-square statistic ({chi_square:.2f})')
            if method == "none":
                method = "statistical-anomaly"

        if lsb_variance < 0.20:
            confidence += 0.2
            indicators.append(f'Low LSB variance ({lsb_variance:.4f})')

        channels = features.get('channels', {})
        for name, ch in channels.items():
            lsb_ratio = ch.get('lsb_ratio', 0.5)
            if abs(lsb_ratio - 0.5) < 0.003:
                confidence += 0.05
                indicators.append(f'{name} channel LSB ratio: {lsb_ratio:.4f}')

        confidence = min(confidence, 1.0)
        has_hidden_data = confidence > 0.4

        # Record metrics
        duration = time.time() - start_time
        result_label = "positive" if has_hidden_data else "negative"
        INFERENCE_LATENCY.labels(model="stego", status="ok").observe(duration)
        INFERENCE_TOTAL.labels(model="stego", result=result_label).inc()
        logger.info(
            "stego_analysis_complete",
            filename=original_filename,
            has_hidden_data=has_hidden_data,
            confidence=round(confidence, 3),
            duration_ms=round(duration * 1000, 1),
        )

        return {
            "filename": original_filename,
            "has_hidden_data": has_hidden_data,
            "confidence": round(confidence, 3),
            "method": method,
            "indicators": indicators,
            "model_version": model_info.get("version"),
            "features": features,
        }

    @staticmethod
    def analyze_network(data: bytes, original_filename: str) -> Dict[str, Any]:
        start_time = time.time()
        result = NetworkFeatureExtractor.extract(data)

        if result.get('error') and result.get('packet_count', 0) == 0:
            return {"error": result['error']}

        # ML Prediction (Isolation Forest)
        model = InferenceService.load_model('network_if_v1')
        is_anomaly_ml = False
        model_info = ModelRegistry.get_model_info('network_if_v1')

        avg_size = result.get('avg_packet_size', 0)
        ports = result.get('unique_ports', 0)
        flows = result.get('unique_flows', 0)
        heur_score = result.get('anomaly_score', 0)

        input_feats = np.array([[avg_size, ports, flows, heur_score]])
        try:
            pred = model.predict(input_feats)[0]
            is_anomaly_ml = (pred == -1)
        except Exception as exc:
            logger.error("inference_failed", model_name="network_if_v1", error_type=type(exc).__name__)
            raise ModelUnavailableError("Required model inference failed") from exc

        heur_is_anom = result.get('is_anomalous', False)

        # Final verdict: Flag if EITHER ML or Heuristic flags it (Conservative security)
        final_is_anom = is_anomaly_ml or heur_is_anom

        # Record metrics
        duration = time.time() - start_time
        result_label = "anomalous" if final_is_anom else "normal"
        INFERENCE_LATENCY.labels(model="network", status="ok").observe(duration)
        INFERENCE_TOTAL.labels(model="network", result=result_label).inc()
        logger.info("network_analysis_complete",
                     filename=original_filename, is_anomalous=final_is_anom,
                     duration_ms=round(duration * 1000, 1))

        return {
            "filename": original_filename,
            "is_anomalous": bool(final_is_anom),
            "ml_anomaly_detected": bool(is_anomaly_ml),
            "heuristic_anomaly_detected": bool(heur_is_anom),
            "model_version": model_info.get("version"),
            **result,
        }
