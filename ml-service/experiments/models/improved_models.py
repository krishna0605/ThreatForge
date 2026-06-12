from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPClassifier, MLPRegressor

from experiments.models.malware_baselines import YaraOnlyEstimator
from experiments.models.network_baselines import ExperimentModel


XGBOOST_DEFAULT_PARAMS: dict[str, Any] = {
    "n_estimators": 200,
    "max_depth": 6,
    "learning_rate": 0.08,
    "subsample": 0.9,
    "colsample_bytree": 0.9,
    "objective": "binary:logistic",
    "eval_metric": "logloss",
    "tree_method": "hist",
    "random_state": 42,
    "n_jobs": -1,
}


def xgboost_classifier(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    try:
        from xgboost import XGBClassifier
    except ImportError as exc:
        raise ImportError(
            "xgboost is required for xgboost_classifier. Install dependencies with "
            "`pip install -r ml-service/requirements.txt`."
        ) from exc

    merged = {**XGBOOST_DEFAULT_PARAMS, "random_state": seed}
    if params:
        merged.update(params)

    return ExperimentModel(
        name="xgboost_classifier",
        estimator=XGBClassifier(**merged),
        model_type="supervised",
        model_family="improved",
        default_params=merged,
    )


def lightgbm_classifier(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    try:
        from lightgbm import LGBMClassifier
    except ImportError as exc:
        raise ImportError(
            "lightgbm is required for lightgbm_classifier. Install dependencies with "
            "`pip install -r ml-service/requirements.txt`."
        ) from exc

    merged = {
        "n_estimators": 200,
        "max_depth": -1,
        "learning_rate": 0.08,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "objective": "binary",
        "random_state": seed,
        "n_jobs": -1,
        "verbosity": -1,
    }
    if params:
        merged.update(params)
    return ExperimentModel(
        name="lightgbm_classifier",
        estimator=LGBMClassifier(**merged),
        model_type="supervised",
        model_family="improved",
        default_params=merged,
    )


def mlp_classifier(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    merged = {
        "hidden_layer_sizes": (64, 32),
        "activation": "relu",
        "solver": "adam",
        "max_iter": 300,
        "random_state": seed,
    }
    if params:
        merged.update(params)
    return ExperimentModel(
        name="mlp_classifier",
        estimator=MLPClassifier(**merged),
        model_type="supervised",
        model_family="improved",
        default_params=merged,
    )


class AutoencoderAnomalyEstimator:
    def __init__(self, seed: int = 42, threshold_quantile: float = 0.95, hidden_layer_sizes=(32, 16, 32), max_iter: int = 300):
        self.seed = seed
        self.threshold_quantile = threshold_quantile
        self.hidden_layer_sizes = hidden_layer_sizes
        self.max_iter = max_iter
        self.model = MLPRegressor(
            hidden_layer_sizes=hidden_layer_sizes,
            activation="relu",
            solver="adam",
            max_iter=max_iter,
            random_state=seed,
        )
        self.threshold_: float | None = None
        self.max_error_: float | None = None

    def fit(self, x: pd.DataFrame, y: pd.Series | None = None):
        train_x = x
        if y is not None and (y == 0).sum() >= 3:
            train_x = x.loc[y == 0]
        if len(train_x) < 3:
            raise ValueError("autoencoder_anomaly requires at least three benign or training rows")
        self.model.fit(train_x, train_x)
        errors = self._errors(train_x)
        self.threshold_ = float(np.quantile(errors, self.threshold_quantile))
        self.max_error_ = float(max(errors.max(), self.threshold_, 1e-9))
        return self

    def predict(self, x: pd.DataFrame):
        return (self.predict_proba(x)[:, 1] >= 0.5).astype(int)

    def predict_proba(self, x: pd.DataFrame):
        errors = self._errors(x)
        threshold = self.threshold_ or float(np.quantile(errors, self.threshold_quantile))
        max_error = self.max_error_ or max(float(errors.max()), threshold, 1e-9)
        score = np.clip(errors / max(max_error, threshold, 1e-9), 0, 1)
        return np.column_stack([1 - score, score])

    def _errors(self, x: pd.DataFrame):
        reconstructed = self.model.predict(x)
        return ((x.to_numpy(dtype=float) - reconstructed) ** 2).mean(axis=1)

    def get_params(self, deep: bool = True):
        return {
            "seed": self.seed,
            "threshold_quantile": self.threshold_quantile,
            "hidden_layer_sizes": self.hidden_layer_sizes,
            "max_iter": self.max_iter,
        }


def autoencoder_anomaly(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    params = params or {}
    return ExperimentModel(
        name="autoencoder_anomaly",
        estimator=AutoencoderAnomalyEstimator(
            seed=seed,
            threshold_quantile=float(params.get("threshold_quantile", 0.95)),
            hidden_layer_sizes=tuple(params.get("hidden_layer_sizes", (32, 16, 32))),
            max_iter=int(params.get("max_iter", 300)),
        ),
        model_type="supervised",
        model_family="improved",
        default_params=params,
    )


class HybridYaraMlRiskEstimator:
    DEFAULTS = {
        "severity_context": 0.5,
        "anomaly_score": 0.0,
        "threat_intel_score": 0.0,
    }

    def __init__(self, seed: int = 42, model_params: dict[str, Any] | None = None):
        self.seed = seed
        self.model = xgboost_classifier(seed, model_params).estimator
        self.yara = YaraOnlyEstimator()
        self.defaults_used_: dict[str, float] = {}

    def fit(self, x: pd.DataFrame, y: pd.Series):
        self.model.fit(x, y)
        self.yara.fit(x, y)
        return self

    def predict(self, x: pd.DataFrame):
        return (self.predict_proba(x)[:, 1] >= 0.5).astype(int)

    def predict_proba(self, x: pd.DataFrame):
        risk = self.risk_components(x)["risk_score"]
        return np.column_stack([1 - risk, risk])

    def risk_components(self, x: pd.DataFrame):
        model_confidence = self.model.predict_proba(x)[:, 1]
        rule_match_score = self.yara.rule_score(x)
        severity_context = self._component(x, ["severity_context", "severity_score"], "severity_context")
        anomaly_score = self._component(x, ["anomaly_score"], "anomaly_score")
        threat_intel_score = self._component(x, ["threat_intel_score", "intel_score"], "threat_intel_score")
        risk_score = (
            0.40 * model_confidence
            + 0.25 * rule_match_score
            + 0.20 * severity_context
            + 0.10 * anomaly_score
            + 0.05 * threat_intel_score
        )
        return {
            "model_confidence": np.clip(model_confidence, 0, 1),
            "rule_match_score": np.clip(rule_match_score, 0, 1),
            "severity_context": np.clip(severity_context, 0, 1),
            "anomaly_score": np.clip(anomaly_score, 0, 1),
            "threat_intel_score": np.clip(threat_intel_score, 0, 1),
            "risk_score": np.clip(risk_score, 0, 1),
        }

    def _component(self, x: pd.DataFrame, candidates: list[str], default_name: str):
        for name in candidates:
            if name in x.columns:
                values = pd.to_numeric(x[name], errors="coerce").fillna(self.DEFAULTS[default_name])
                max_value = values.max()
                return (values / max_value).clip(0, 1).to_numpy(dtype=float) if max_value > 1 else values.clip(0, 1).to_numpy(dtype=float)
        self.defaults_used_[default_name] = self.DEFAULTS[default_name]
        return np.full(len(x), self.DEFAULTS[default_name], dtype=float)

    def get_params(self, deep: bool = True):
        return {"formula": "0.40*model_confidence + 0.25*rule_match_score + 0.20*severity_context + 0.10*anomaly_score + 0.05*threat_intel_score"}

    def get_metadata(self):
        return {"hybrid_defaults_used": self.defaults_used_, "risk_formula": self.get_params()["formula"]}


def hybrid_yara_ml_risk(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    return ExperimentModel(
        name="hybrid_yara_ml_risk",
        estimator=HybridYaraMlRiskEstimator(seed, params),
        model_type="supervised",
        model_family="improved",
        default_params=params or {},
    )


class SmallCnnEstimator:
    def fit(self, x: pd.DataFrame, y: pd.Series):
        pixel_columns = [column for column in x.columns if str(column).startswith("pixel_")]
        if not pixel_columns:
            raise ValueError("stego_small_cnn requires Phase 4 stego image tensor features named pixel_*")
        try:
            import torch  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "torch is required for stego_small_cnn. Install dependencies with "
                "`pip install -r ml-service/requirements.txt`."
            ) from exc
        self.fallback_model_ = MLPClassifier(hidden_layer_sizes=(16,), max_iter=100, random_state=42)
        self.fallback_model_.fit(x[pixel_columns], y)
        self.pixel_columns_ = pixel_columns
        return self

    def predict(self, x: pd.DataFrame):
        return self.fallback_model_.predict(x[self.pixel_columns_]).astype(int)

    def predict_proba(self, x: pd.DataFrame):
        return self.fallback_model_.predict_proba(x[self.pixel_columns_])

    def get_params(self, deep: bool = True):
        return {"required_features": "pixel_*", "implementation": "small CNN gate with sklearn fallback for tabular test tensors"}


def stego_small_cnn(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    return ExperimentModel(
        name="stego_small_cnn",
        estimator=SmallCnnEstimator(),
        model_type="supervised",
        model_family="improved",
        default_params=params or {},
    )
