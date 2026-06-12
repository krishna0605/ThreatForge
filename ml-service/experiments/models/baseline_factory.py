from __future__ import annotations

from experiments.models.network_baselines import (
    BaselineModel,
    decision_tree,
    isolation_forest,
    logistic_regression,
    majority_classifier,
    random_forest,
)
from experiments.models.improved_models import xgboost_classifier
from experiments.models.improved_models import (
    autoencoder_anomaly,
    hybrid_yara_ml_risk,
    lightgbm_classifier,
    mlp_classifier,
    stego_small_cnn,
)
from experiments.models.malware_baselines import (
    malware_lightgbm_baseline,
    malware_logistic_regression,
    malware_random_forest,
    malware_xgboost_baseline,
    yara_only_baseline,
)
from experiments.models.stego_baselines import (
    chi_square_heuristic_baseline,
    histogram_random_forest,
    lsb_heuristic_baseline,
    stego_statistical_ensemble,
)


FACTORIES = {
    "majority_classifier": majority_classifier,
    "logistic_regression": logistic_regression,
    "decision_tree": decision_tree,
    "random_forest": random_forest,
    "isolation_forest": isolation_forest,
    "xgboost_classifier": xgboost_classifier,
    "lightgbm_classifier": lightgbm_classifier,
    "mlp_classifier": mlp_classifier,
    "autoencoder_anomaly": autoencoder_anomaly,
    "hybrid_yara_ml_risk": hybrid_yara_ml_risk,
    "stego_small_cnn": stego_small_cnn,
    "yara_only_baseline": yara_only_baseline,
    "malware_logistic_regression": malware_logistic_regression,
    "malware_random_forest": malware_random_forest,
    "malware_lightgbm_baseline": malware_lightgbm_baseline,
    "malware_xgboost_baseline": malware_xgboost_baseline,
    "lsb_heuristic_baseline": lsb_heuristic_baseline,
    "chi_square_heuristic_baseline": chi_square_heuristic_baseline,
    "histogram_random_forest": histogram_random_forest,
    "stego_statistical_ensemble": stego_statistical_ensemble,
}


def build_baseline(name: str, seed: int, params: dict | None = None) -> BaselineModel:
    return build_model(name, seed, params)


def build_model(name: str, seed: int, params: dict | None = None) -> BaselineModel:
    if name not in FACTORIES:
        raise ValueError(f"Unsupported experiment model: {name}")
    try:
        return FACTORIES[name](seed, params)
    except TypeError:
        return FACTORIES[name](seed)


def supported_baselines() -> list[str]:
    return sorted(name for name, factory in FACTORIES.items() if name not in IMPROVED_MODELS)


def supported_models() -> list[str]:
    return sorted(FACTORIES)


IMPROVED_MODELS = {
    "xgboost_classifier",
    "lightgbm_classifier",
    "mlp_classifier",
    "autoencoder_anomaly",
    "hybrid_yara_ml_risk",
    "stego_statistical_ensemble",
    "stego_small_cnn",
}
