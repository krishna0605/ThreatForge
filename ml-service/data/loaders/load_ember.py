from __future__ import annotations

import json
import os
from statistics import mean, pstdev

import pandas as pd

from data.loaders.base import BaseLoader, DatasetLoadError
from data.schemas import LoadedDataset
from data.validation.dataset_validator import ensure_no_executables, require_files


class EmberLoader(BaseLoader):
    def load(self) -> LoadedDataset:
        all_files = [path for path in self.raw_path.rglob("*") if path.is_file()]
        ensure_no_executables(all_files)

        feature_files = [
            path for path in all_files
            if path.suffix.lower() in {".jsonl", ".json", ".csv"}
        ]
        require_files(feature_files, "EMBER feature or metadata")

        frames: list[pd.DataFrame] = []
        for path in feature_files:
            if path.suffix.lower() == ".csv":
                frame = pd.read_csv(path, low_memory=False)
            elif path.suffix.lower() == ".jsonl":
                frame = pd.DataFrame(_read_ember_jsonl(path))
            else:
                payload = json.loads(path.read_text(encoding="utf-8"))
                rows = payload if isinstance(payload, list) else [payload]
                frame = pd.DataFrame(_extract_ember_features(row) for row in rows)
            frame["source_file"] = path.name
            frames.append(frame)

        data = pd.concat(frames, ignore_index=True)
        return LoadedDataset(
            dataset_id=self.record.dataset_id,
            task=self.record.task,
            frame=data,
            source_files=[str(path) for path in feature_files],
            metadata={"feature_source": "ember_feature_vectors_only"},
        )


def load(manifest, record) -> LoadedDataset:
    return EmberLoader(manifest, record).load()


def _read_ember_jsonl(path):
    max_rows = int(os.getenv("EMBER_MAX_ROWS_PER_FILE", "3000"))
    rows = []
    with path.open(encoding="utf-8") as handle:
        for index, line in enumerate(handle):
            if index >= max_rows:
                break
            if line.strip():
                rows.append(_extract_ember_features(json.loads(line)))
    return rows


def _extract_ember_features(row):
    features = {
        "sha256": row.get("sha256", ""),
        "label": row.get("label"),
        "avclass": row.get("avclass", ""),
    }
    histogram = row.get("histogram", []) or []
    byteentropy = row.get("byteentropy", []) or []
    features.update(_sequence_stats("histogram", histogram))
    features.update(_sequence_stats("byteentropy", byteentropy))

    for prefix in ("general", "strings"):
        for key, value in (row.get(prefix) or {}).items():
            if isinstance(value, (int, float, bool)):
                features[f"{prefix}_{key}"] = value

    header = row.get("header") or {}
    for section_name, values in header.items():
        if isinstance(values, dict):
            for key, value in values.items():
                if isinstance(value, (int, float, bool)):
                    features[f"header_{section_name}_{key}"] = value

    sections = (row.get("section") or {}).get("sections", []) or []
    features["section_count"] = len(sections)
    features["section_entropy_mean"] = _safe_mean(section.get("entropy") for section in sections)
    features["section_size_mean"] = _safe_mean(section.get("size") for section in sections)
    features["section_vsize_mean"] = _safe_mean(section.get("vsize") for section in sections)

    imports = row.get("imports") or {}
    features["import_library_count"] = len(imports)
    features["import_function_count"] = sum(len(functions or []) for functions in imports.values())
    exports = row.get("exports") or []
    features["export_count"] = len(exports)

    directories = row.get("datadirectories") or []
    features["data_directory_count"] = len(directories)
    features["data_directory_size_sum"] = sum(
        float(item.get("size", 0) or 0) for item in directories if isinstance(item, dict)
    )
    return features


def _sequence_stats(prefix, values):
    numeric = [float(value) for value in values if isinstance(value, (int, float))]
    if not numeric:
        return {f"{prefix}_mean": 0.0, f"{prefix}_std": 0.0, f"{prefix}_max": 0.0}
    return {
        f"{prefix}_mean": mean(numeric),
        f"{prefix}_std": pstdev(numeric) if len(numeric) > 1 else 0.0,
        f"{prefix}_max": max(numeric),
    }


def _safe_mean(values):
    numeric = [float(value) for value in values if isinstance(value, (int, float))]
    return mean(numeric) if numeric else 0.0
