"""The limits from training must decide the score and the label."""
import pytest

from app.ml.scale import label_of, score_of

LIMITS = {'lowest': -8, 'suspicious': -1, 'malicious': 2, 'highest': 9}


@pytest.mark.parametrize('rating, score, label', [
    (-20, 0, 'safe'), (-1.01, 49.9, 'safe'), (-1, 50, 'suspicious'), (1.99, 79.9, 'suspicious'), (2, 80, 'malicious'),
    (50, 100, 'malicious'),
])
def test_the_limits_decide_the_label(rating, score, label):
    assert score_of(rating, LIMITS) == pytest.approx(score, abs=0.1)
    assert label_of(score_of(rating, LIMITS)) == label
