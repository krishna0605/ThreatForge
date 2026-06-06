from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data.schemas import DatasetRecord, Manifest


class ManifestError(ValueError):
    """Raised when the dataset manifest is missing or malformed."""


def load_manifest(path: str | Path) -> Manifest:
    manifest_path = Path(path).resolve()
    if not manifest_path.exists():
        raise ManifestError(f"Manifest not found: {manifest_path}")

    try:
        payload: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ManifestError(f"Manifest is not valid JSON: {exc}") from exc

    if "datasets" not in payload or not isinstance(payload["datasets"], list):
        raise ManifestError("Manifest must contain a datasets list")

    try:
        datasets = [DatasetRecord(**item) for item in payload["datasets"]]
    except TypeError as exc:
        raise ManifestError(f"Manifest dataset entry has missing or unexpected fields: {exc}") from exc
    return Manifest(
        schema_version=str(payload.get("schema_version", "")),
        last_updated=str(payload.get("last_updated", "")),
        datasets=datasets,
        manifest_path=manifest_path,
    )


def get_dataset(manifest: Manifest, dataset_id: str) -> DatasetRecord:
    for dataset in manifest.datasets:
        if dataset.dataset_id == dataset_id:
            return dataset
    raise ManifestError(f"Dataset '{dataset_id}' not found in manifest")


def repo_root_from_manifest(manifest: Manifest) -> Path:
    return manifest.manifest_path.parent.parent


def resolve_repo_path(manifest: Manifest, relative_path: str) -> Path:
    return (repo_root_from_manifest(manifest) / relative_path).resolve()
