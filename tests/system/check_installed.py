"""Scans programs that are installed on this Windows computer and counts the warnings.

They are ordinary programs, so each warning is most likely a false alarm. The files are only
read. Started by `python local/start.py installed 500`.
"""
import os
import random
import time
from collections import Counter
from itertools import islice

from client import Client, Refused

MOST_FLAGGED = 0.02
LIMIT = 45 * 1024 * 1024
AT_ONCE = 90  # the backend takes 100 uploads a minute from one address
FOLDERS = ((r'C:\Windows\System32', 1), (r'C:\Windows\SysWOW64', 1), (r'C:\Program Files', 5))


def programs(count: int) -> list[str]:
    """A mixed choice, always the same one on the same computer."""
    found = []
    for top, depth in FOLDERS:
        for folder, inner, names in os.walk(top):
            if folder.count(os.sep) - top.count(os.sep) + 1 >= depth:
                inner.clear()
            found += [os.path.join(folder, name) for name in sorted(names) if name.lower().endswith(('.exe', '.dll'))]
    random.Random(4).shuffle(found)
    return list(islice(filter(is_program, found), count))


def is_program(path: str) -> bool:
    try:
        with open(path, 'rb') as file:
            return 1000 < os.path.getsize(path) < LIMIT and file.read(2) == b'MZ'
    except OSError:
        return False


def upload(client: Client, path: str) -> str:
    """Send one file, and wait when the backend asks for a break."""
    with open(path, 'rb') as file:
        data = file.read()
    for pause in (15, 25, 25, 0):
        try:
            return client.upload(os.path.basename(path), data)
        except Refused as answer:
            if answer.status != 429 or not pause:
                raise
            time.sleep(pause)
    raise AssertionError('not reached')


def run(client: Client, count: int) -> bool:
    paths = programs(count)
    results, slowest = Counter(), (0.0, '')
    for start in range(0, len(paths), AT_ONCE):
        started, scans = time.monotonic(), {}
        try:
            for path in paths[start:start + AT_ONCE]:
                scans[upload(client, path)] = path
            client.wait(list(scans), seconds=120)
            for scan_id, path in scans.items():
                scan = client.scan(scan_id)
                results[scan['verdict'] or scan['status']] += 1
                slowest = max(slowest, (scan['duration_seconds'] or 0, path))
                if scan['verdict'] != 'clean':
                    titles = '; '.join(finding['title'] for finding in scan['findings'])
                    print(f"{scan['verdict'] or scan['status']:11} {scan['score'] or 0:3}  {path}  {titles}", flush=True)
        finally:
            if scans:
                client.ask('/reports/batch-delete', {'ids': list(scans)})
        if start + AT_ONCE < len(paths):
            time.sleep(max(0.0, 61 - (time.monotonic() - started)))
    flagged = len(paths) - results['clean']
    print(f'\n{len(paths)} installed programs, {flagged} not called clean ({flagged / max(1, len(paths)):.1%}).'
          f' The slowest took {slowest[0]:.2f} seconds: {slowest[1]}')
    return bool(paths) and flagged <= MOST_FLAGGED * len(paths)
