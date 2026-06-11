from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier


@dataclass
class ExperimentModel:
    name: str
    estimator: Any
    model_type: str
    model_family: str = "baseline"
    default_params: dict[str, Any] | None = None

    @property
    def is_unsupervised(self) -> bool:
        return self.model_type == "unsupervised_anomaly"

    def fit(self, x: pd.DataFrame, y: pd.Series) -> None:
        if self.is_unsupervised:
            self.estimator.fit(x)
        else:
            self.estimator.fit(x, y)

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        raw = self.estimator.predict(x)
        if self.is_unsupervised:
            return np.where(raw == -1, 1, 0)
        return raw.astype(int)

    def score_samples(self, x: pd.DataFrame) -> np.ndarray | None:
        if hasattr(self.estimator, "predict_proba"):
            proba = self.estimator.predict_proba(x)
            if proba.shape[1] == 1:
                return np.zeros(len(x))
            return proba[:, 1]
        if self.is_unsupervised and hasattr(self.estimator, "decision_function"):
            return -self.estimator.decision_function(x)
        if hasattr(self.estimator, "decision_function"):
            return self.estimator.decision_function(x)
        return None

    def get_metadata(self) -> dict[str, Any]:
        if hasattr(self.estimator, "get_metadata"):
            return self.estimator.get_metadata()
        return {}


BaselineModel = ExperimentModel


def majority_classifier(seed: int) -> BaselineModel:
    return BaselineModel(
        name="majority_classifier",
        estimator=DummyClassifier(strategy="most_frequent", random_state=seed),
        model_type="supervised",
        model_family="baseline",
    )


def logistic_regression(seed: int) -> BaselineModel:
    return BaselineModel(
        name="logistic_regression",
        estimator=LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed),
        model_type="supervised",
        model_family="baseline",
    )


def decision_tree(seed: int) -> BaselineModel:
    return BaselineModel(
        name="decision_tree",
        estimator=DecisionTreeClassifier(max_depth=12, class_weight="balanced", random_state=seed),
        model_type="supervised",
        model_family="baseline",
    )


def random_forest(seed: int) -> BaselineModel:
    return BaselineModel(
        name="random_forest",
        estimator=RandomForestClassifier(
            n_estimators=100,
            max_depth=None,
            class_weight="balanced",
            n_jobs=-1,
            random_state=seed,
        ),
        model_type="supervised",
        model_family="baseline",
    )


def isolation_forest(seed: int) -> BaselineModel:
    return BaselineModel(
        name="isolation_forest",
        estimator=IsolationForest(contamination="auto", random_state=seed, n_jobs=-1),
        model_type="unsupervised_anomaly",
        model_family="baseline",
    )
