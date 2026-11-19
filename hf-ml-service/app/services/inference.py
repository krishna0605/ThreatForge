"""Loads the verified models once and rates uploaded files with them."""
import time
from typing import Any

import structlog

from app.core.metrics import INFERENCE_LATENCY, INFERENCE_TOTAL, MODEL_LOAD_TOTAL
from app.ml.forest import Forest
from app.services import pictures, programs, traffic
from app.services.model_registry import ModelRegistry, ModelRegistryError

logger = structlog.get_logger(__name__)


class ModelUnavailableError(RuntimeError):
    """Raised when a required, verified model cannot be loaded."""


class InferenceService:
    _models: dict[str, Forest] = {}

    @classmethod
    def load_model(cls, model_name: str) -> Forest:
        if model_name in cls._models:
            return cls._models[model_name]
        try:
            model = Forest.load(ModelRegistry.verify_model_artifact(model_name))
            info = ModelRegistry.get_model_info(model_name)
            if (model.feature_set, model.features) != (info['feature_set'], info['feature_count']):
                raise ModelUnavailableError('The model reads other values than the manifest says')
        except Exception as exc:
            MODEL_LOAD_TOTAL.labels(model=model_name, status='error').inc()
            logger.error('model_load_failed', model_name=model_name, error_type=type(exc).__name__)
            raise ModelUnavailableError('Required model is unavailable') from exc
        cls._models[model_name] = model
        MODEL_LOAD_TOTAL.labels(model=model_name, status='success').inc()
        logger.info('model_loaded', model_name=model_name, model_version=info['version'])
        return model

    @classmethod
    def readiness(cls) -> dict[str, dict[str, Any]]:
        """Load every required model, and say for each one whether that worked."""
        try:
            required = ModelRegistry.get_required_models()
        except ModelRegistryError as exc:
            logger.error('model_preload_failed', error_type=type(exc).__name__)
            return {'registry': {'ready': False, 'version': None}}
        status = {}
        for name, info in required.items():
            try:
                cls.load_model(name)
                ready = True
            except ModelUnavailableError:
                ready = False
            status[name] = {'ready': ready, 'version': info.get('version')}
        return status

    @classmethod
    def reset_model_cache(cls):
        cls._models = {}

    @classmethod
    def _rate(cls, name: str, rate, data: bytes, filename: str) -> dict[str, Any]:
        started = time.perf_counter()
        model, info = cls.load_model(name), ModelRegistry.get_model_info(name)
        result = rate(data, model, info['limits'])
        if 'error' in result:
            return result
        seconds = time.perf_counter() - started
        INFERENCE_LATENCY.labels(model=name, status='ok').observe(seconds)
        INFERENCE_TOTAL.labels(model=name, result=result['label']).inc()
        logger.info('file_rated', model=name, score=result['score'], label=result['label'], duration_ms=round(seconds * 1000, 1))
        return {'filename': filename, 'model_version': info['version'], **result}

    @classmethod
    def analyze_program(cls, data: bytes, filename: str) -> dict[str, Any]:
        return cls._rate(programs.MODEL, programs.rate_program, data, filename)

    @classmethod
    def analyze_picture(cls, data: bytes, filename: str) -> dict[str, Any]:
        return cls._rate(pictures.MODEL, pictures.rate_picture, data, filename)

    @classmethod
    def analyze_capture(cls, data: bytes, filename: str) -> dict[str, Any]:
        return cls._rate(traffic.MODEL, traffic.rate_capture, data, filename)
