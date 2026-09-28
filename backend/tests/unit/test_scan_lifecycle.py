"""Scan job validation, upload cleanup and the stale-scan reaper."""
import os
import time
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.services import scan_reaper, scan_runner
from tests.fake_supabase import FakeSupabase


def _job(tmp_path, **overrides):
    sample = tmp_path / "sample.bin"
    sample.write_bytes(b"MZ\x90\x00")
    job = {
        'scan_id': 'scan-1',
        'scan_file_id': 'file-1',
        'user_id': 'user-1',
        'file_path': str(sample),
        'filename': 'sample.bin',
    }
    job.update(overrides)
    return job


def test_upload_removed_after_successful_scan(monkeypatch, tmp_path):
    job = _job(tmp_path)
    monkeypatch.setattr(scan_runner, '_run_scan', lambda job: False)

    scan_runner.perform_scan_job(job)

    assert not (tmp_path / "sample.bin").exists()


def test_upload_removed_even_when_scan_raises(monkeypatch, tmp_path):
    job = _job(tmp_path)

    def boom(job):
        raise RuntimeError("scanner crashed")

    monkeypatch.setattr(scan_runner, '_run_scan', boom)

    with pytest.raises(RuntimeError):
        scan_runner.perform_scan_job(job)
    assert not (tmp_path / "sample.bin").exists()


def test_job_missing_fields_is_failed_not_run(monkeypatch, tmp_path):
    job = _job(tmp_path, scan_file_id=None)
    ran, failed = [], []
    monkeypatch.setattr(scan_runner, '_run_scan', lambda job: ran.append(job))
    monkeypatch.setattr(scan_runner, '_mark_failed', lambda scan_id: failed.append(scan_id))

    scan_runner.perform_scan_job(job)

    assert ran == []
    assert failed == ['scan-1']
    assert not (tmp_path / "sample.bin").exists()


def test_upload_kept_when_a_retry_makes_sense(monkeypatch, tmp_path):
    monkeypatch.setattr(scan_runner, '_run_scan', lambda job: True)
    scan_runner.perform_scan_job(_job(tmp_path))
    assert (tmp_path / "sample.bin").exists()


@pytest.mark.parametrize("job", [None, "not a dict", 42])
def test_non_dict_job_is_ignored(job):
    scan_runner.perform_scan_job(job)  # must not raise


def test_remove_upload_tolerates_missing_file(tmp_path):
    scan_runner.remove_upload(str(tmp_path / "gone.bin"))
    scan_runner.remove_upload(None)


NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
LONG_AGO, JUST_NOW = '2026-12-12T09:00:00+00:00', '2026-12-12T11:55:00+00:00'


def test_reaper_only_fails_scans_that_stopped(monkeypatch):
    database = FakeSupabase(scans=[
        {'id': 'stuck', 'status': 'running', 'created_at': LONG_AGO, 'options': None},
        {'id': 'done', 'status': 'completed', 'created_at': LONG_AGO, 'options': {}},
        {'id': 'new', 'status': 'queued', 'created_at': JUST_NOW, 'options': {}},
        {'id': 'tried-again', 'status': 'running', 'created_at': LONG_AGO,
         'options': {'restarted_at': JUST_NOW}},
        {'id': 'stuck-again', 'status': 'queued', 'created_at': LONG_AGO,
         'options': {'restarted_at': LONG_AGO}},
    ])
    monkeypatch.setattr(scan_reaper, 'supabase', database)
    monkeypatch.setenv('SCAN_STALE_MINUTES', '30')

    assert scan_reaper.reap_stale_scans(now=NOW) == 2
    assert {row['id']: row['status'] for row in database.rows('scans')} == {
        'stuck': 'failed', 'done': 'completed', 'new': 'queued', 'tried-again': 'running', 'stuck-again': 'failed'}
    assert scan_reaper.reap_stale_scans(now=NOW) == 0


def test_reaper_swallows_database_errors(monkeypatch):
    fake = MagicMock()
    fake.table.side_effect = RuntimeError("supabase down")
    monkeypatch.setattr(scan_reaper, 'supabase', fake)

    assert scan_reaper.reap_stale_scans() == 0


def test_old_uploads_are_removed_after_an_hour(tmp_path, monkeypatch):
    monkeypatch.delenv('SCAN_STALE_MINUTES', raising=False)
    old, new = (tmp_path / f'{uuid.uuid4()}_{name}' for name in ('old.exe', 'new.exe'))
    other = tmp_path / 'notes.txt'
    now = time.time()
    for path, age in ((old, 61), (new, 59), (other, 600)):
        path.write_bytes(b'x')
        os.utime(path, (now - age * 60,) * 2)

    assert scan_reaper.remove_old_uploads(str(tmp_path), now=now) == 1
    assert (old.exists(), new.exists(), other.exists()) == (False, True, True)
    assert scan_reaper.remove_old_uploads(str(tmp_path / 'missing')) == 0
    assert scan_reaper.remove_old_uploads(None) == 0


@pytest.mark.parametrize("value,expected", [("15", 15), ("0", 1), ("junk", 30)])
def test_stale_window_from_env(monkeypatch, value, expected):
    monkeypatch.setenv('SCAN_STALE_MINUTES', value)
    assert scan_reaper.stale_after_minutes() == expected
