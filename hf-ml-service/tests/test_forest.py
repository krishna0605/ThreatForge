"""Tests for models that are kept as number tables."""
import numpy as np
import pytest

from app.ml.forest import Forest


def tables(**changes):
    """Two trees: 'value 0 up to 1.5', and 'value 1 up to 0' with one more step."""
    one = np.inf
    return {
        'feature': np.array([0, 0, 0, 1, 0, 0, 0, 0], dtype=np.int16),
        'threshold': np.array([1.5, one, one, 0, one, 10, one, one], dtype=np.float32),
        'left': np.array([1, 1, 2, 4, 4, 6, 6, 7], dtype=np.int32),
        'right': np.array([2, 1, 2, 5, 4, 7, 6, 7], dtype=np.int32),
        'value': np.array([0, -1, 1, 0.5, 0, 1, 2, 4], dtype=np.float32),
        'roots': np.array([0, 3], dtype=np.int32),
        'depth': np.array(2), 'features': np.array(2), 'feature_set': np.array('demo-1'),
        **changes,
    }


@pytest.mark.parametrize('values, rating', [([1, 0], -1), ([1.5, 1], 1), ([2, 0], 1), ([2, 1], 3), ([11, 1], 5)])
def test_adds_up_all_trees(values, rating):
    forest = Forest(tables())
    assert forest.rate(np.array(values, dtype=np.float32)) == rating
    assert forest.rate_many(np.array([values], dtype=np.float32)).tolist() == [rating]


def test_says_which_value_moved_the_rating():
    rating, moved = Forest(tables()).explain(np.array([11, 1], dtype=np.float32))
    # Start of both trees 0 + 0.5, then value 0 adds 1 + 3 and value 1 adds 0.5.
    assert moved.tolist() == [4, 0.5]
    assert rating == 0.5 + moved.sum()


def test_file_holds_numbers_only(tmp_path):
    np.savez_compressed(tmp_path / 'good.npz', **tables())
    assert Forest.load(tmp_path / 'good.npz').feature_set == 'demo-1'
    np.savez_compressed(tmp_path / 'bad.npz', **tables(value=np.array([print] * 8, dtype=object)))
    with pytest.raises(ValueError):
        Forest.load(tmp_path / 'bad.npz')


@pytest.mark.parametrize('changes', [
    {'left': np.array([1, 1, 2, 4, 4, 6, 6, 70], dtype=np.int32)},
    {'feature': np.array([0, 0, 0, 9, 0, 0, 0, 0], dtype=np.int16)},
    {'roots': np.array([-1, 3], dtype=np.int32)},
    {'value': np.zeros(3, dtype=np.float32)},
])
def test_refuses_tables_that_do_not_fit(changes):
    with pytest.raises(ValueError):
        Forest(tables(**changes))


def test_refuses_the_wrong_number_of_values():
    with pytest.raises(ValueError):
        Forest(tables()).rate(np.zeros(5, dtype=np.float32))
