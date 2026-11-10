"""Decision trees kept as plain number tables.

A model file holds numbers only, so opening one can never run code. All trees are walked at the
same time, which takes about a millisecond for one file.
"""
from pathlib import Path

import numpy as np

COLUMNS = ('feature', 'threshold', 'left', 'right', 'value')


class Forest:
    """Trees that each add a little to one number. Higher means more likely."""

    def __init__(self, tables: dict[str, np.ndarray]):
        self.feature, self.threshold, self.left, self.right, self.value = (tables[name] for name in COLUMNS)
        self.roots = tables['roots']
        self.depth = int(tables['depth'])
        self.features = int(tables['features'])
        self.feature_set = str(tables['feature_set'])
        nodes = len(self.feature)
        if any(len(tables[name]) != nodes for name in COLUMNS) or not 0 < len(self.roots) <= nodes:
            raise ValueError('The tables of this model do not fit together')
        for table, limit in ((self.left, nodes), (self.right, nodes), (self.roots, nodes), (self.feature, self.features)):
            if table.min() < 0 or table.max() >= limit:
                raise ValueError('This model points to a place that does not exist')

    @classmethod
    def load(cls, path: str | Path) -> 'Forest':
        with np.load(path, allow_pickle=False) as file:
            return cls({name: file[name] for name in file.files})

    def rate(self, values: np.ndarray) -> float:
        """The sum of all trees for one file."""
        return self.explain(values)[0]

    def explain(self, values: np.ndarray) -> tuple[float, np.ndarray]:
        """The sum of all trees, and how much each value moved it up or down."""
        if len(values) != self.features:
            raise ValueError(f'This model reads {self.features} values, not {len(values)}')
        node = self.roots
        moved = np.zeros(self.features)
        for _ in range(self.depth):
            feature = self.feature[node]
            following = np.where(values[feature] <= self.threshold[node], self.left[node], self.right[node])
            # A leaf leads to itself, so it moves nothing.
            np.add.at(moved, feature, self.value[following] - self.value[node])
            node = following
        return float(self.value[node].sum(dtype=np.float64)), moved

    def rate_many(self, rows: np.ndarray, size: int = 4096) -> np.ndarray:
        """The same for many files at once. Used in training."""
        result = []
        for start in range(0, len(rows), size):
            block = rows[start:start + size]
            line = np.arange(len(block))[:, None]
            node = np.broadcast_to(self.roots, (len(block), len(self.roots)))
            for _ in range(self.depth):
                node = np.where(block[line, self.feature[node]] <= self.threshold[node], self.left[node], self.right[node])
            result.append(self.value[node].sum(axis=1, dtype=np.float64))
        return np.concatenate(result) if result else np.zeros(0)
