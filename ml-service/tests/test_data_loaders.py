import json
from pathlib import Path

import pandas as pd
import pytest

from data.loaders.load_cicids2017 import CICIDS2017Loader
from data.loaders.load_ember import EmberLoader
from data.registry import get_dataset, load_manifest


def _manifest_with_root(tmp_path: Path, dataset_id: str, raw_path: str) -> Path:
    root = tmp_path
    datasets = {
        "cicids2017": {
            "dataset_id": "cicids2017",
            "name": "CICIDS2017",
            "priority": "primary",
            "task": "network_anomaly_detection",
            "status": "source_verified",
            "source_url": "source",
            "license_or_terms": "verify",
            "raw_path": raw_path,
            "interim_path": "datasets/interim/cicids2017/",
            "processed_path": "datasets/processed/cicids2017/",
            "download_required": True,
            "commit_raw": False,
            "commit_processed": False,
            "safe_to_handle_on_dev_machine": True,
            "contains_malware_binaries": False,
            "requires_isolated_environment": False,
            "requires_account": False,
            "planned_loader": "loader",
            "planned_preprocessor": "preprocessor",
            "planned_splitter": "splitter",
            "notes": "test",
        },
        "ember": {
            "dataset_id": "ember",
            "name": "EMBER",
            "priority": "secondary",
            "task": "malware_feature_classification",
            "status": "source_verified",
            "source_url": "source",
            "license_or_terms": "verify",
            "raw_path": raw_path,
            "interim_path": "datasets/interim/ember/",
            "processed_path": "datasets/processed/ember/",
            "download_required": True,
            "commit_raw": False,
            "commit_processed": False,
            "safe_to_handle_on_dev_machine": True,
            "contains_malware_binaries": False,
            "requires_isolated_environment": False,
            "requires_account": False,
            "planned_loader": "loader",
            "planned_preprocessor": "preprocessor",
            "planned_splitter": "splitter",
            "notes": "test",
        },
    }
    manifest = root / "datasets" / "dataset_manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"schema_version": "1.0", "last_updated": "today", "datasets": [datasets[dataset_id]]}))
    return manifest


def test_cicids2017_loader_reads_tiny_fixture(tmp_path):
    raw_dir = tmp_path / "datasets" / "raw" / "cicids2017"
    raw_dir.mkdir(parents=True)
    pd.DataFrame(
        {
            " Flow Duration": [10, 20],
            "Total Fwd Packets": [3, 4],
            "Label": ["BENIGN", "DoS"],
        }
    ).to_csv(raw_dir / "flows.csv", index=False)
    manifest = load_manifest(_manifest_with_root(tmp_path, "cicids2017", "datasets/raw/cicids2017/"))
    record = get_dataset(manifest, "cicids2017")

    loaded = CICIDS2017Loader(manifest, record).load()

    assert "flow_duration" in loaded.frame.columns
    assert "total_fwd_packets" in loaded.frame.columns
    assert "label" in loaded.frame.columns
    assert len(loaded.frame) == 2


def test_ember_loader_refuses_executable_inputs(tmp_path):
    raw_dir = tmp_path / "datasets" / "raw" / "ember"
    raw_dir.mkdir(parents=True)
    (raw_dir / "sample.exe").write_bytes(b"MZ")
    manifest = load_manifest(_manifest_with_root(tmp_path, "ember", "datasets/raw/ember/"))
    record = get_dataset(manifest, "ember")

    with pytest.raises(ValueError, match="Executable-like files"):
        EmberLoader(manifest, record).load()
