from __future__ import annotations

from abc import ABC, abstractmethod

from data.schemas import LoadedDataset, ProcessedDataset


class PreprocessingError(RuntimeError):
    """Raised when a dataset cannot be safely preprocessed."""


class BasePreprocessor(ABC):
    @abstractmethod
    def preprocess(self, dataset: LoadedDataset) -> ProcessedDataset:
        """Preprocess a loaded dataset."""

