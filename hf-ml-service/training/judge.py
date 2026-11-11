"""Chooses limits, and counts what a model finds with them."""
import os

import numpy as np

# Measured: with every core at work, one step takes seventeen times as long.
THREADS = min(12, os.cpu_count() or 1)


def limit_for(clean: np.ndarray, false_alarms: float) -> float:
    """The lowest rating that at most this share of the harmless files reaches."""
    return float(np.quantile(clean, 1 - false_alarms, method='higher'))


def limits_from(ratings: np.ndarray, truth: np.ndarray, false_alarms: dict[str, float]) -> dict[str, float]:
    """One limit for each allowed share of false alarms, and the ends of the scale."""
    clean = ratings[truth == 0]
    return {
        'lowest': round(float(np.quantile(ratings, 0.01)), 4),
        **{name: round(limit_for(clean, share), 4) for name, share in false_alarms.items()},
        'highest': round(float(np.quantile(ratings, 0.99)), 4),
    }


def share_found(ratings: np.ndarray, limit: float) -> float:
    return round(float((ratings >= limit).mean()), 4)


def area_under(ratings: np.ndarray, truth: np.ndarray) -> float:
    """How often a harmful file is rated above a harmless one. 0.5 is guessing, 1 is perfect."""
    _, place, count = np.unique(ratings, return_inverse=True, return_counts=True)
    rank = (np.cumsum(count) - (count - 1) / 2)[place]
    harmful = int((truth == 1).sum())
    return round(float((rank[truth == 1].sum() - harmful * (harmful + 1) / 2) / (harmful * (len(truth) - harmful))), 4)
