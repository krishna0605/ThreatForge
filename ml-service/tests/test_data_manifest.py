import json
from pathlib import Path

from data.cli import main
from data.registry import ManifestError, load_manifest
from data.validation.manifest_validator import validate_manifest


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "datasets" / "dataset_manifest.json"


def test_manifest_validator_accepts_current_manifest():
    assert validate_manifest(MANIFEST) == []


def test_manifest_loader_rejects_missing_required_fields(tmp_path):
    bad_manifest = tmp_path / "bad_manifest.json"
    bad_manifest.write_text(json.dumps({"schema_version": "1.0", "datasets": [{"dataset_id": "bad"}]}))

    try:
        load_manifest(bad_manifest)
    except ManifestError as exc:
        assert "missing or unexpected fields" in str(exc)
    else:
        raise AssertionError("Expected ManifestError")


def test_cli_validate_manifest_success():
    assert main(["validate-manifest", "--manifest", str(MANIFEST)]) == 0

