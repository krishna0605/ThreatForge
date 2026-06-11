from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from experiments.models.network_baselines import ExperimentModel


class LsbHeuristicEstimator:
    def __init__(self, deviation_threshold: float = 0.03):
        self.deviation_threshold = deviation_threshold

    def fit(self, x: pd.DataFrame, y: pd.Series | None = None):
        return self

    def predict(self, x: pd.DataFrame):
        return (self.predict_proba(x)[:, 1] >= 0.5).astype(int)

    def predict_proba(self, x: pd.DataFrame):
        score = _lsb_score(x, self.deviation_threshold)
        return np.column_stack([1 - score, score])

    def get_params(self, deep: bool = True):
        return {"deviation_threshold": self.deviation_threshold}


class ChiSquareHeuristicEstimator:
    def __init__(self, threshold: float | None = None):
        self.threshold = threshold
        self.learned_threshold_: float | None = None

    def fit(self, x: pd.DataFrame, y: pd.Series | None = None):
        chi = _column(x, "chi_square")
        self.learned_threshold_ = float(self.threshold if self.threshold is not None else chi.median())
        return self

    def predict(self, x: pd.DataFrame):
        return (self.predict_proba(x)[:, 1] >= 0.5).astype(int)

    def predict_proba(self, x: pd.DataFrame):
        chi = _column(x, "chi_square")
        threshold = self.learned_threshold_ if self.learned_threshold_ is not None else max(float(chi.median()), 1.0)
        score = (chi / max(threshold * 2, 1.0)).clip(0, 1).to_numpy(dtype=float)
        return np.column_stack([1 - score, score])

    def get_params(self, deep: bool = True):
        return {"threshold": self.threshold}


def lsb_heuristic_baseline(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    params = params or {}
    return ExperimentModel(
        name="lsb_heuristic_baseline",
        estimator=LsbHeuristicEstimator(float(params.get("deviation_threshold", 0.03))),
        model_type="supervised",
        model_family="baseline",
        default_params=params,
    )


def chi_square_heuristic_baseline(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    params = params or {}
    return ExperimentModel(
        name="chi_square_heuristic_baseline",
        estimator=ChiSquareHeuristicEstimator(params.get("threshold")),
        model_type="supervised",
        model_family="baseline",
        default_params=params,
    )


def histogram_random_forest(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    merged = {"n_estimators": 100, "class_weight": "balanced", "n_jobs": -1, "random_state": seed}
    if params:
        merged.update(params)
    return ExperimentModel(
        name="histogram_random_forest",
        estimator=RandomForestClassifier(**merged),
        model_type="supervised",
        model_family="baseline",
        default_params=merged,
    )


def stego_statistical_ensemble(seed: int, params: dict[str, Any] | None = None) -> ExperimentModel:
    estimators = [
        ("rf", RandomForestClassifier(n_estimators=50, random_state=seed, n_jobs=-1)),
        ("lr", LogisticRegression(max_iter=500, random_state=seed)),
        ("dt", DecisionTreeClassifier(max_depth=6, random_state=seed)),
    ]
    return ExperimentModel(
        name="stego_statistical_ensemble",
        estimator=VotingClassifier(estimators=estimators, voting="soft"),
        model_type="supervised",
        model_family="improved",
        default_params=params or {},
    )


def _lsb_score(x: pd.DataFrame, deviation_threshold: float):
    if "lsb_ones_ratio_deviation" in x.columns:
        deviation = pd.to_numeric(x["lsb_ones_ratio_deviation"], errors="coerce").fillna(1).abs()
    elif "lsb_ratio" in x.columns:
        ratio = pd.to_numeric(x["lsb_ratio"], errors="coerce").fillna(0)
        deviation = (ratio - 0.5).abs()
    else:
        deviation = pd.Series([1.0] * len(x), index=x.index)
    return (1 - (deviation / max(deviation_threshold, 1e-6))).clip(0, 1).to_numpy(dtype=float)


def _column(x: pd.DataFrame, name: str):
    if name not in x.columns:
        return pd.Series([0.0] * len(x), index=x.index)
    return pd.to_numeric(x[name], errors="coerce").fillna(0)
