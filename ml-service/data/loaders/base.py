from __future__ import annotations

import re
from abc import ABC, abstractmethod
from pathlib import Path

from data.schemas import DatasetRecord, LoadedDataset, Manifest


class DatasetLoadError(RuntimeError):
    """Raised when a dataset cannot be loaded safely."""


class BaseLoader(ABC):
    def __init__(self, manifest: Manifest, record: DatasetRecord):
        self.manifest = manifest
        self.record = record
        self.repo_root = manifest.manifest_path.parent.parent
        self.raw_path = (self.repo_root / record.raw_path).resolve()

    @abstractmethod
    def load(self) -> LoadedDataset:
        """Load a dataset from its local raw path."""


def normalize_column_name(name: str) -> str:
    normalized = name.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized)
    return normalized.strip("_")


def find_label_column(columns: list[str], candidates: list[str]) -> str | None:
    normalized = {normalize_column_name(column): column for column in columns}
    for candidate in candidates:
        key = normalize_column_name(candidate)
        if key in normalized:
            return normalized[key]
    return None

