"""Release hf-ml-service/ to the Hugging Face Space as a single commit.

Uses the Hub upload API rather than `git push`: the Space must contain the
model files (runtime downloads are disabled), and the Hub rejects
binary files pushed over plain git. Files in the Space that are no longer in
hf-ml-service/ are removed in the same commit, so the Space mirrors the repo.

Usage:
    python .github/scripts/release_hf_space.py            # needs HF_TOKEN, HF_SPACE_NAME
    python .github/scripts/release_hf_space.py --dry-run  # list what would be uploaded
    python .github/scripts/release_hf_space.py --source ../older-checkout/hf-ml-service

The release workflow passes --source so that this script always comes from the
current commit while the files come from the version being released. Versions
from before this script existed can then be released again to roll back.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_SOURCE = Path(__file__).resolve().parents[2] / "hf-ml-service"

# Local-only files that must never reach the Space.
IGNORE_PATTERNS = [
    ".venv/*", "venv/*", "*/__pycache__/*", "__pycache__/*", "*.pyc",
    ".pytest_cache/*", ".coverage", "htmlcov/*", "release-manifest.json", ".env", ".env.*",
]

# Everything the Space should hold comes from hf-ml-service/; remote files
# matching these patterns but absent locally are deleted. The Hub-managed
# .gitattributes is deliberately not listed.
DELETE_PATTERNS = [
    "*.py", "*.txt", "*.md", "Dockerfile", ".dockerignore", ".gitignore",
    "app/*", "inference/*", "models/*", "scripts/*", "tests/*", "training/*",
]


def _ignored(relative: str) -> bool:
    return any(fnmatch.fnmatch(relative, pattern) for pattern in IGNORE_PATTERNS)


def files_to_upload(source: Path) -> list[Path]:
    return sorted(
        path for path in source.rglob("*")
        if path.is_file() and not _ignored(path.relative_to(source).as_posix())
    )


def missing_models(source: Path, files: list[Path]) -> list[str]:
    """Every model that the service needs to start must be part of the upload."""
    folder = source / "app" / "ml" / "models"
    listed = json.loads((folder / "model_registry.json").read_text(encoding="utf-8"))["models"].values()
    return [model["filename"] for model in listed if model.get("active") and folder / model["filename"] not in files]


def current_commit(source: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="list files and exit without uploading")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="hf-ml-service folder to release")
    args = parser.parse_args()

    source = args.source.resolve()
    files = files_to_upload(source)
    total = sum(path.stat().st_size for path in files)
    models = [p for p in files if p.suffix == ".joblib"]
    print(f"{len(files)} files, {total / 1024:.0f} KiB, {len(models)} model artifacts from {source.name}/")
    if len(models) < 3:
        print("error: expected the 3 bundled .joblib models under app/ml/models/", file=sys.stderr)
        return 1
    if args.dry_run:
        for path in files:
            print("  " + path.relative_to(source).as_posix())
        return 0

    token = os.environ.get("HF_TOKEN")
    space = os.environ.get("HF_SPACE_NAME")
    if not token or not space:
        print("error: HF_TOKEN and HF_SPACE_NAME must be set", file=sys.stderr)
        return 1

    from huggingface_hub import HfApi

    api = HfApi(token=token)
    previous = api.space_info(space).sha
    release_sha = current_commit(source)
    result = api.upload_folder(
        repo_id=space,
        repo_type="space",
        folder_path=str(source),
        commit_message=f"Release {release_sha}",
        ignore_patterns=IGNORE_PATTERNS,
        delete_patterns=DELETE_PATTERNS,
    )
    print(f"previous_space_commit={previous}")
    print(f"space_commit={result.oid}")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(
                "### ML Space release\n"
                f"- Repository commit: `{release_sha}`\n"
                f"- Space commit: `{result.oid}` (previous: `{previous}`)\n"
                "- Roll back by re-running this workflow with an older commit as `ref`.\n"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
