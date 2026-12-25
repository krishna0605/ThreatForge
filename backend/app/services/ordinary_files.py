"""Ordinary files that every server has anyway, to try new rules on.

A rule that finds something in these will also find it in many files that people upload.
"""
import ssl
import sysconfig
from pathlib import Path

import yara

LARGEST = 10_000_000
SECONDS = 2


def _samples():
    packages = Path(sysconfig.get_path('purelib'))
    libraries = Path(sysconfig.get_config_var('LIBDIR') or '/usr/lib')
    texts = [path.read_bytes() for path in sorted(packages.glob('*.dist-info/METADATA'))]
    yield 'a text about software', [b'\n'.join(texts)] if texts else []
    yield 'a Windows program', (path.read_bytes() for path in sorted(packages.rglob('*.exe')))
    yield 'a Linux program', (
        path.read_bytes() for path in (*sorted(libraries.glob('libpython*.so.*')), Path(ssl._ssl.__file__))
        if path.is_file() and path.stat().st_size < LARGEST)


def matched_by(content: str) -> list[str]:
    """The kinds of ordinary files in which a valid rule finds something."""
    rules = yara.compile(source=content, includes=False)
    found = []
    for kind, files in _samples():
        try:
            if any(rules.match(data=data, timeout=SECONDS) for data in files):
                found.append(kind)
        except yara.Error:  # too slow, which the test of a rule reports itself
            continue
    return found


def warning(content: str) -> dict | None:
    found = matched_by(content)
    if not found:
        return None
    return {'line': None, 'message': (
        f"This rule also matches ordinary files, such as {' and '.join(found)}. "
        'Every match raises the score, so look for something that only harmful files have.')}
