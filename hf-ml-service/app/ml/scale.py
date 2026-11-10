"""Turns the scale of a model into a score from 0 to 100, with 50 and 80 as the limits."""
import numpy as np

SUSPICIOUS, MALICIOUS = 50, 80


def score_of(rating: float, limits: dict[str, float]) -> float:
    """The limits were chosen in training, by how many harmless files may be flagged by mistake."""
    return round(float(np.interp(
        rating, [limits['lowest'], limits['suspicious'], limits['malicious'], limits['highest']],
        [0, SUSPICIOUS, MALICIOUS, 100],
    )), 1)


def label_of(score: float) -> str:
    return 'malicious' if score >= MALICIOUS else 'suspicious' if score >= SUSPICIOUS else 'safe'
