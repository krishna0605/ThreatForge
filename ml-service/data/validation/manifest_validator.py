from __future__ import annotations

from pathlib import Path

from data.registry import load_manifest, repo_root_from_manifest


REQUIRED_FIELDS = {
    "dataset_id",
    "name",
    "priority",
    "task",
    "status",
    "source_url",
    "license_or_terms",
    "raw_path",
    "interim_path",
    "processed_path",
    "download_required",
    "commit_raw",
    "commit_processed",
    "safe_to_handle_on_dev_machine",
    "contains_malware_binaries",
    "requires_isolated_environment",
    "requires_account",
    "planned_loader",
    "planned_preprocessor",
    "planned_splitter",
    "notes",
}

ALLOWED_STATUSES = {
    "planned",
    "source_verified",
    "downloaded_local",
    "documented",
    "ready_for_phase_4",
    "deferred",
}


def validate_manifest(path: str | Path) -> list[str]:
    manifest = load_manifest(path)
    root = repo_root_from_manifest(manifest)
    errors: list[str] = []
    ids: list[str] = []

    for record in manifest.datasets:
        raw = record.__dict__
        missing = REQUIRED_FIELDS - set(raw)
        if missing:
            errors.append(f"{record.dataset_id}: missing fields {sorted(missing)}")
        if record.dataset_id in ids:
            errors.append(f"{record.dataset_id}: duplicate dataset id")
        ids.append(record.dataset_id)
        if record.status not in ALLOWED_STATUSES:
            errors.append(f"{record.dataset_id}: invalid status '{record.status}'")
        if record.commit_raw or record.commit_processed:
            errors.append(f"{record.dataset_id}: raw/processed commit flags must be false")
        if record.contains_malware_binaries:
            errors.append(f"{record.dataset_id}: manifest must not allow malware binaries")

        card = root / "datasets" / "cards" / f"{record.dataset_id}.md"
        if not card.exists():
            errors.append(f"{record.dataset_id}: missing dataset card {card}")

    return errors
