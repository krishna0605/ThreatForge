from __future__ import annotations

from data.preprocessors.base import BasePreprocessor, PreprocessingError
from data.schemas import LoadedDataset, ProcessedDataset


class StegoPreprocessor(BasePreprocessor):
    def preprocess(self, dataset: LoadedDataset) -> ProcessedDataset:
        frame = dataset.frame.copy()
        if "label" not in frame.columns:
            raise PreprocessingError("Stego metadata requires a label column")
        if "source_image_id" not in frame.columns:
            frame["source_image_id"] = frame.get("image_path", frame.index).astype(str)

        labels = frame["label"].astype(str).str.strip().str.lower()
        frame["target_binary"] = labels.apply(lambda value: 0 if value in {"cover", "clean", "0"} else 1)

        feature_columns = [
            column for column in frame.columns
            if column not in {"label", "target_binary", "image_path", "source_file"}
        ]

        return ProcessedDataset(
            dataset_id=dataset.dataset_id,
            task=dataset.task,
            frame=frame,
            features=feature_columns,
            targets=["target_binary"],
            metadata={
                **dataset.metadata,
                "preprocessing_steps": [
                    "Validated stego metadata",
                    "Mapped labels to target_binary",
                    "Preserved source_image_id for grouped splitting",
                ],
                "known_limitations": [
                    "Image feature extraction and CNN tensor generation are deferred.",
                ],
            },
        )


def preprocess(dataset: LoadedDataset) -> ProcessedDataset:
    return StegoPreprocessor().preprocess(dataset)

