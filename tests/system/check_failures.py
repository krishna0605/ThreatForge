"""Switches parts of the running system off and checks what a scan does then.

A scan may be late or incomplete, but it always ends, and it is never called clean when a
check is missing. Started by `python local/start.py check`, after the files.
"""
import random
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable

from client import Client, Refused

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from tests.windows_program import program  # noqa: E402

LIMIT = 50 * 1024 * 1024
FORM = 2048  # what a form adds to the file
CASES = (
    'two_at_once', 'largest_file', 'website_answers_meanwhile', 'models_are_off', 'queue_is_off', 'database_is_off',
    'restart_during_a_scan',
)


class Failures:
    def __init__(self, client: Client, compose: Callable):
        self.client, self.compose = client, compose
        self.started: list[str] = []
        self.report: list[str] = []

    def upload(self, name: str, data: bytes) -> str:
        self.started.append(self.client.upload(name, data))
        return self.started[-1]

    def wait_for(self, address: str, seconds: float = 60) -> None:
        give_up = time.monotonic() + seconds
        while True:
            try:
                with urllib.request.urlopen(address, timeout=2):
                    return
            except OSError:
                if time.monotonic() > give_up:
                    raise
                time.sleep(0.3)

    # ── The cases ──

    def two_at_once(self):
        """Two people upload at the same moment."""
        ids = [None, None]

        def send(number):
            ids[number] = self.upload(f'tool-{number}.exe', program(code=bytes([number]) * 900))
        threads = [threading.Thread(target=send, args=(number,)) for number in (0, 1)]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        scans = [self.client.result(scan_id) for scan_id in ids]
        assert [scan['files'][0]['filename'] for scan in scans] == ['tool-0.exe', 'tool-1.exe']
        assert all(scan['complete'] for scan in scans)

    def largest_file(self):
        """A file of 50 MB is scanned, a larger one is refused."""
        scan = self.client.result(self.upload('recording.bin', random.Random(1).randbytes(LIMIT - FORM)))
        assert scan['status'] == 'completed' and scan['files'][0]['file_size'] == LIMIT - FORM, scan['status']
        assert scan['duration_seconds'] < 10, scan['duration_seconds']
        try:
            self.upload('too-large.bin', bytes(LIMIT + 1))
            raise AssertionError('a file above the limit was accepted')
        except Refused as answer:
            assert answer.status == 413, answer

    def website_answers_meanwhile(self):
        """The website keeps answering while large files are read."""
        ids = [self.upload(f'large-{number}.bin', random.Random(number).randbytes(LIMIT - FORM)) for number in range(2)]
        slowest, asked = 0.0, 0
        while self.client.scan(ids[-1])['status'] in ('queued', 'running'):
            started = time.monotonic()
            with urllib.request.urlopen(f'{self.client.address}/health/live', timeout=20):
                slowest, asked = max(slowest, time.monotonic() - started), asked + 1
            time.sleep(0.02)
        assert asked > 5, 'the scans were over too soon'
        # Reading a file in one go would hold up the answers for several seconds.
        assert slowest < 1, f'one answer took {slowest:.2f} seconds'

    def models_are_off(self):
        """Without the analysis service a program is not called clean, and can be tried again."""
        self.compose('stop', '--timeout', '2', 'ml')
        try:
            scan_id = self.upload('tool.exe', program())
            scan = self.client.result(scan_id)
        finally:
            self.compose('start', 'ml')
        failed = [check['id'] for check in scan['checks'] if check['state'] == 'failed']
        state = (scan['verdict'], failed, scan['can_retry'])
        assert state == ('incomplete', ['malware'], True), state
        self.compose('up', '-d', '--wait', '--no-recreate', '--no-deps', 'ml')
        self.client.ask(f'/scans/{scan_id}/retry', {})
        scan = self.client.result(scan_id)
        assert scan['complete'] and scan['verdict'] != 'incomplete', scan['verdict']

    def queue_is_off(self):
        """Without Redis the scan runs in the process that took the file."""
        self.compose('stop', '--timeout', '2', 'redis')
        try:
            scan = self.client.result(self.upload('note.txt', b'The queue is off.'), seconds=30)
            assert scan['complete'], scan['status']
        finally:
            self.compose('start', 'redis')
        scan = self.client.result(self.upload('note.txt', b'The queue is back.'), seconds=30)
        assert scan['complete'], scan['status']

    def restart_during_a_scan(self):
        """The backend is killed while it works. Every scan is finished afterwards."""
        size = 30 * 1024 * 1024
        ids = [self.upload(f'large-{number}.bin', random.Random(number).randbytes(size)) for number in range(3)]
        self.compose('kill', 'backend')
        self.compose('start', 'backend')
        self.wait_for(f'{self.client.address}/health/live')
        states = [self.client.scan(scan_id)['status'] for scan_id in ids]
        assert set(states) & {'queued', 'running'}, 'all scans had ended before the restart, so nothing was tested'
        self.client.wait(ids, seconds=90)
        scans = [self.client.scan(scan_id) for scan_id in ids]
        assert [scan['status'] for scan in scans] == ['completed'] * 3, [scan['status'] for scan in scans]
        for scan in scans:
            titles = [finding['title'] for finding in scan['findings']]
            assert len(titles) == len(set(titles)), 'findings are stored twice'

    def database_is_off(self):
        """An upload is refused with a message instead of hanging."""
        self.compose('stop', '--timeout', '2', 'rest')
        try:
            started = time.monotonic()
            try:
                self.upload('note.txt', b'The database is off.')
                raise AssertionError('the upload was accepted')
            except Refused as answer:
                assert answer.status >= 500 and time.monotonic() - started < 30, answer
        finally:
            self.compose('start', 'rest')
        self.wait_for('http://127.0.0.1:54321/rest/v1/')
        assert self.client.result(self.upload('note.txt', b'The database is back.'))['complete']


def run(client: Client, compose: Callable, names=(), kind=Failures, cases=CASES) -> int:
    """Returns how many cases went wrong."""
    failures, bad = kind(client, compose), 0
    for name in names or cases:
        case, failures.report = getattr(failures, name), []
        started = time.monotonic()
        try:
            case()
            wrong = ''
        except (AssertionError, OSError, Refused, KeyError) as error:
            wrong, bad = f'{type(error).__name__}: {error}', bad + 1
        seconds = time.monotonic() - started
        print(f"{'WRONG' if wrong else 'ok':5}  {case.__doc__.splitlines()[0]:86} {seconds:5.1f} s  {wrong}", flush=True)
        for line in failures.report:
            print(f'         {line}', flush=True)
    client.delete(failures.started)
    return bad
