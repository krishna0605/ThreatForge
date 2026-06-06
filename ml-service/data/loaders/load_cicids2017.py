from __future__ import annotations

from pathlib import Path

import pandas as pd

from data.loaders.base import BaseLoader, DatasetLoadError, normalize_column_name
from data.schemas import LoadedDataset
from data.validation.dataset_validator import require_files


class CICIDS2017Loader(BaseLoader):
    def load(self) -> LoadedDataset:
        csv_files = sorted(self.raw_path.rglob("*.csv"))
        require_files(csv_files, "CICIDS2017 CSV flow")

        frames: list[pd.DataFrame] = []
        original_columns: dict[str, str] = {}
        for path in csv_files:
            frame = pd.read_csv(path, low_memory=False)
            renamed = {column: normalize_column_name(column) for column in frame.columns}
            original_columns.update({new: old for old, new in renamed.items()})
            frame = frame.rename(columns=renamed)
            frame["source_file"] = path.name
            frames.append(frame)

        data = pd.concat(frames, ignore_index=True)
        if "label" not in data.columns:
            raise DatasetLoadError("CICIDS2017 CSV files must contain a Label/label column")

        return LoadedDataset(
            dataset_id=self.record.dataset_id,
            task=self.record.task,
            frame=data,
            source_files=[str(path) for path in csv_files],
            metadata={"original_columns": original_columns},
        )


def load(manifest, record) -> LoadedDataset:
    return CICIDS2017Loader(manifest, record).load()

