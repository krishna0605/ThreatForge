"""Saves a trained LightGBM model as the number tables that the service reads."""
import numpy as np

from app.ml.forest import Forest


def tables_of(booster, feature_set: str) -> dict[str, np.ndarray]:
    columns = {'feature': [], 'threshold': [], 'left': [], 'right': [], 'value': []}
    roots, deepest = [], 0

    def add(node: dict, depth: int) -> int:
        nonlocal deepest
        deepest = max(deepest, depth)
        at = len(columns['value'])
        leaf = 'leaf_value' in node
        if not leaf and node['decision_type'] != '<=':
            raise ValueError('Only trees with number limits can be saved')
        columns['feature'].append(0 if leaf else node['split_feature'])
        columns['threshold'].append(np.inf if leaf else node['threshold'])
        columns['value'].append(node['leaf_value'] if leaf else node['internal_value'])
        columns['left'].append(at)
        columns['right'].append(at)
        if not leaf:
            columns['left'][at] = add(node['left_child'], depth + 1)
            columns['right'][at] = add(node['right_child'], depth + 1)
        return at

    model = booster.dump_model()
    for tree in model['tree_info']:
        roots.append(add(tree['tree_structure'], 0))

    exact = np.array(columns['threshold'])
    short = exact.astype(np.float32)
    # Rounding a limit up could send a value the other way, so round down.
    short = np.where(short.astype(np.float64) > exact, np.nextafter(short, np.float32(-np.inf)), short)
    return {
        'feature': np.array(columns['feature'], dtype=np.int16),
        'threshold': short.astype(np.float32),
        'left': np.array(columns['left'], dtype=np.int32),
        'right': np.array(columns['right'], dtype=np.int32),
        'value': np.array(columns['value'], dtype=np.float32),
        'roots': np.array(roots, dtype=np.int32),
        'depth': np.array(deepest),
        'features': np.array(model['max_feature_idx'] + 1),
        'feature_set': np.array(feature_set),
    }


def save(booster, feature_set: str, path, sample: np.ndarray) -> Forest:
    """Write the file and make sure that it rates a sample exactly like the original."""
    np.savez_compressed(path, **tables_of(booster, feature_set))
    forest = Forest.load(path)
    apart = np.abs(forest.rate_many(sample) - booster.predict(sample, raw_score=True)).max()
    if apart > 1e-3:
        raise ValueError(f'The saved model differs from the trained one by up to {apart}')
    return forest
