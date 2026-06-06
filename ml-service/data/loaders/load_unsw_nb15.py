from __future__ import annotations

import pandas as pd

from data.loaders.base import BaseLoader, DatasetLoadError, normalize_column_name
from data.schemas import LoadedDataset
from data.validation.dataset_validator import require_files


class UNSWNB15Loader(BaseLoader):
    def load(self) -> LoadedDataset:
        csv_files = _select_unsw_csvs(self.raw_path)
        require_files(csv_files, "UNSW-NB15 CSV")

        frames: list[pd.DataFrame] = []
        original_columns: dict[str, str] = {}
        for path in csv_files:
            frame = _read_csv_with_fallback(path)
            renamed = {column: normalize_column_name(column) for column in frame.columns}
            original_columns.update({new: old for old, new in renamed.items()})
            frame = frame.rename(columns=renamed)
            frame["source_file"] = path.name
            frames.append(frame)

        data = pd.concat(frames, ignore_index=True)
        if "label" not in data.columns and "attack_cat" not in data.columns:
            raise DatasetLoadError("UNSW-NB15 files must contain label or attack_cat")

        return LoadedDataset(
            dataset_id=self.record.dataset_id,
            task=self.record.task,
            frame=data,
            source_files=[str(path) for path in csv_files],
            metadata={"original_columns": original_columns},
        )


def load(manifest, record) -> LoadedDataset:
    return UNSWNB15Loader(manifest, record).load()


def _select_unsw_csvs(raw_path):
    train_test = sorted(raw_path.rglob("UNSW_NB15_*set.csv"))
    if train_test:
        return train_test
    return sorted(path for path in raw_path.rglob("*.csv") if "features" not in path.name.lower())


def _read_csv_with_fallback(path):
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin1"):
        try:
            return pd.read_csv(path, low_memory=False, encoding=encoding)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, low_memory=False, encoding="latin1", encoding_errors="replace")
