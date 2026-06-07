from __future__ import annotations

import pandas as pd

from data.loaders.base import BaseLoader, DatasetLoadError
from data.schemas import LoadedDataset
from data.validation.dataset_validator import require_files


class StegoLoader(BaseLoader):
    def load(self) -> LoadedDataset:
        metadata_files = sorted(self.raw_path.rglob("*.csv")) + sorted(self.raw_path.rglob("*.json"))
        require_files(metadata_files, "steganography metadata")

        frames: list[pd.DataFrame] = []
        for path in metadata_files:
            if path.suffix.lower() == ".csv":
                frame = pd.read_csv(path, low_memory=False)
            else:
                frame = pd.read_json(path)
            frame["source_file"] = path.name
            frames.append(frame)

        data = pd.concat(frames, ignore_index=True)
        required = {"image_path", "label"}
        if not required.issubset(set(data.columns)):
            raise DatasetLoadError("Stego metadata must contain image_path and label columns")

        return LoadedDataset(
            dataset_id=self.record.dataset_id,
            task=self.record.task,
            frame=data,
            source_files=[str(path) for path in metadata_files],
            metadata={"image_loading": "deferred", "requires_source_image_grouping": True},
        )


def load(manifest, record) -> LoadedDataset:
    return StegoLoader(manifest, record).load()

