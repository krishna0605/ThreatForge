from __future__ import annotations

import numpy as np
import pandas as pd

from data.preprocessors.base import BasePreprocessor, PreprocessingError
from data.schemas import LoadedDataset, ProcessedDataset
from data.validation.leakage_checks import leakage_warnings


BENIGN_LABELS = {"benign", "normal", "0"}
LABEL_COLUMNS = {"label", "attack_cat", "target_binary", "target_multiclass"}
NON_FEATURE_COLUMNS = LABEL_COLUMNS | {"source_file"}


class NetworkPreprocessor(BasePreprocessor):
    def preprocess(self, dataset: LoadedDataset) -> ProcessedDataset:
        frame = dataset.frame.copy()
        raw_rows = len(frame)
        steps: list[str] = []

        frame = frame.drop_duplicates().reset_index(drop=True)
        steps.append("Dropped exact duplicate rows")

        frame = frame.replace([np.inf, -np.inf], np.nan)
        steps.append("Replaced infinite numeric values with missing values")

        label_column = "label" if "label" in frame.columns else "attack_cat" if "attack_cat" in frame.columns else None
        if not label_column:
            raise PreprocessingError("Network data requires label or attack_cat")

        frame = frame.dropna(subset=[label_column]).reset_index(drop=True)
        steps.append(f"Dropped rows missing {label_column}")

        normalized_labels = frame[label_column].astype(str).str.strip().str.lower()
        frame["target_binary"] = normalized_labels.apply(lambda value: 0 if value in BENIGN_LABELS else 1)
        frame["target_multiclass"] = normalized_labels.str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_")
        steps.append("Mapped labels to target_binary and target_multiclass")

        categorical_mappings: dict[str, dict[str, int]] = {}
        feature_columns = [column for column in frame.columns if column not in NON_FEATURE_COLUMNS]

        for column in feature_columns:
            numeric = pd.to_numeric(frame[column], errors="coerce")
            if numeric.notna().sum() >= max(1, int(len(frame) * 0.9)):
                frame[column] = numeric
            else:
                values = sorted(frame[column].astype(str).fillna("missing").unique().tolist())
                mapping = {value: idx for idx, value in enumerate(values)}
                categorical_mappings[column] = mapping
                frame[column] = frame[column].astype(str).fillna("missing").map(mapping)

        feature_columns = [column for column in feature_columns if frame[column].notna().any()]
        frame[feature_columns] = frame[feature_columns].fillna(frame[feature_columns].median(numeric_only=True))
        frame[feature_columns] = frame[feature_columns].fillna(0)
        steps.append("Encoded categorical columns and filled numeric missing values")

        warnings = leakage_warnings(list(frame.columns))
        metadata = {
            **dataset.metadata,
            "raw_rows": raw_rows,
            "after_cleaning_rows": len(frame),
            "categorical_mappings": categorical_mappings,
            "dropped_columns": [],
            "leakage_warnings": warnings,
            "preprocessing_steps": steps,
            "known_limitations": [
                "Offline benchmark data may not generalize to production traffic.",
                "Class imbalance and leakage-prone fields must be reviewed before modeling.",
            ],
        }

        return ProcessedDataset(
            dataset_id=dataset.dataset_id,
            task=dataset.task,
            frame=frame,
            features=feature_columns,
            targets=["target_binary", "target_multiclass"],
            metadata=metadata,
        )


def preprocess(dataset: LoadedDataset) -> ProcessedDataset:
    return NetworkPreprocessor().preprocess(dataset)

