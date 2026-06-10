from __future__ import annotations

from pathlib import Path


EXECUTABLE_SUFFIXES = {".exe", ".dll", ".bin", ".apk", ".scr"}


def ensure_no_executables(paths: list[Path]) -> None:
    blocked = [str(path) for path in paths if path.suffix.lower() in EXECUTABLE_SUFFIXES]
    if blocked:
        raise ValueError(f"Executable-like files are not allowed in the research pipeline: {blocked}")


def require_files(paths: list[Path], description: str) -> None:
    if not paths:
        raise FileNotFoundError(f"No {description} files found. Download the dataset manually into the configured raw path.")

