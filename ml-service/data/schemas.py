from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class DatasetRecord:
    dataset_id: str
    name: str
    priority: str
    task: str
    status: str
    source_url: str
    license_or_terms: str
    raw_path: str
    interim_path: str
    processed_path: str
    download_required: bool
    commit_raw: bool
    commit_processed: bool
    safe_to_handle_on_dev_machine: bool
    contains_malware_binaries: bool
    requires_isolated_environment: bool
    requires_account: bool
    planned_loader: str
    planned_preprocessor: str
    planned_splitter: str
    notes: str
    local_download_verified_at: str | None = None
    local_file_count: int | None = None


@dataclass(frozen=True)
class Manifest:
    schema_version: str
    last_updated: str
    datasets: list[DatasetRecord]
    manifest_path: Path


@dataclass
class LoadedDataset:
    dataset_id: str
    task: str
    frame: pd.DataFrame
    source_files: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProcessedDataset:
    dataset_id: str
    task: str
    frame: pd.DataFrame
    features: list[str]
    targets: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)
