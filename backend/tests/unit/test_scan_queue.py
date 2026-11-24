"""Unit tests for the scan queue worker (Redis + local fallback)."""
import json
import queue
import threading
from unittest.mock import MagicMock

import pytest
import redis

from app.services import scan_queue
from app.utils import redis_client as redis_client_module


class _Stop(BaseException):
    """Escapes the worker's `except Exception` so tests can end the loop."""


class _Redis:
    """Keeps lists like Redis does. `steps` are what the waiting command does first: wait in vain,
    or fail. An empty queue ends the test."""

    def __init__(self, *jobs, steps=()):
        self.lists = {scan_queue.QUEUE_NAME: [job if isinstance(job, str) else json.dumps(job) for job in jobs]}
        self.values, self.steps = {}, list(steps)

    def blmove(self, source, target, timeout, *ends):
        assert (source, ends) == (scan_queue.QUEUE_NAME, ('LEFT', 'RIGHT'))
        if self.steps:
            raise self.steps.pop(0)
        if not self.lists[source]:
            raise _Stop()
        self.lists.setdefault(target, []).append(self.lists[source].pop(0))
        return self.lists[target][-1]

    def lmove(self, source, target, *ends):
        assert ends == ('RIGHT', 'LEFT')
        if self.lists.get(source):
            self.lists[target].insert(0, self.lists[source].pop())
            return self.lists[target][0]

    def lrem(self, name, count, value):
        self.lists[name].remove(value)

    def scan_iter(self, pattern):
        return [name for name, jobs in self.lists.items() if jobs and name.startswith(pattern.rstrip('*'))]

    def set(self, name, value, ex):
        self.values[name] = value

    def exists(self, name):
        return name in self.values

    def incr(self, name):
        self.values[name] = self.values.get(name, 0) + 1
        return self.values[name]

    def expire(self, name, seconds):
        assert name in self.values

    def delete(self, name):
        self.values.pop(name, None)

    @property
    def left_behind(self):
        return [job for jobs in self.lists.values() for job in jobs]


@pytest.fixture
def ran_jobs(monkeypatch):
    ran = []
    monkeypatch.setattr('app.services.scan_runner.perform_scan_job',
                        lambda job: ran.append(job['scan_id'] + (' again' if job.get('retry') else '')))
    monkeypatch.setattr(scan_queue, '_local_queue', queue.Queue())
    monkeypatch.setattr(scan_queue, 'REDIS_RETRY_DELAY_SECONDS', 0)
    monkeypatch.setattr(scan_queue, '_reap', lambda app: None)
    return ran


@pytest.fixture
def work(monkeypatch):
    """Let the worker run until the queue is empty."""
    def run(fake):
        monkeypatch.setattr(scan_queue, 'get_blocking_redis_client', lambda _: fake)
        with pytest.raises(_Stop):
            scan_queue._worker_loop(MagicMock())
        return fake
    return run


def _job(scan_id):
    return {'scan_id': scan_id}


def test_blocking_client_read_timeout_outlasts_blpop(monkeypatch):
    shared = redis.from_url('redis://localhost:6379/0', socket_timeout=0.5, decode_responses=True)
    monkeypatch.setattr(redis_client_module, 'redis_client', shared)

    blocking = redis_client_module.get_blocking_redis_client(scan_queue.BLOCK_TIMEOUT_SECONDS)

    timeout = blocking.connection_pool.connection_kwargs['socket_timeout']
    assert timeout > scan_queue.BLOCK_TIMEOUT_SECONDS
    # The shared fast-fail client is left untouched.
    assert shared.connection_pool.connection_kwargs['socket_timeout'] == 0.5


def test_blocking_client_is_none_without_redis(monkeypatch):
    monkeypatch.setattr(redis_client_module, 'redis_client', None)
    assert redis_client_module.get_blocking_redis_client(2) is None


def test_worker_keeps_using_redis_after_transient_error(monkeypatch, ran_jobs):
    fake = _ScriptedRedis([
        redis.exceptions.TimeoutError('Timeout reading from socket'),
        (scan_queue.QUEUE_NAME, json.dumps(_job('after-timeout'))),
        _Stop(),
    ])
    monkeypatch.setattr(scan_queue, 'get_blocking_redis_client', lambda _t: fake)

    with pytest.raises(_Stop):
        scan_queue._worker_loop(MagicMock())

    assert ran_jobs == ['after-timeout']


def test_failing_job_does_not_kill_worker(monkeypatch, ran_jobs):
    def perform(job):
        if job['scan_id'] == 'bad':
            raise KeyError('scan_file_id')
        ran_jobs.append(job['scan_id'])

    monkeypatch.setattr('app.services.scan_runner.perform_scan_job', perform)
    fake = _ScriptedRedis([
        (scan_queue.QUEUE_NAME, json.dumps(_job('bad'))),
        (scan_queue.QUEUE_NAME, 'not json'),
        (scan_queue.QUEUE_NAME, json.dumps(_job('good'))),
        _Stop(),
    ])
    monkeypatch.setattr(scan_queue, 'get_blocking_redis_client', lambda _t: fake)

    with pytest.raises(_Stop):
        scan_queue._worker_loop(MagicMock())

    assert ran_jobs == ['good']


def test_local_jobs_are_served_alongside_redis(monkeypatch, ran_jobs):
    scan_queue._local_queue.put(_job('local'))
    fake = _ScriptedRedis([
        (scan_queue.QUEUE_NAME, json.dumps(_job('remote'))),
        _Stop(),
    ])
    monkeypatch.setattr(scan_queue, 'get_blocking_redis_client', lambda _t: fake)

    with pytest.raises(_Stop):
        scan_queue._worker_loop(MagicMock())

    assert ran_jobs == ['local', 'remote']
    assert scan_queue._local_queue.unfinished_tasks == 0


def test_ensure_worker_restarts_dead_thread(monkeypatch):
    dead = MagicMock()
    dead.is_alive.return_value = False
    monkeypatch.setattr(scan_queue, '_worker_thread', dead)
    started = []

    class FakeThread:
        def __init__(self, target, args, daemon):
            self.daemon = daemon

        def start(self):
            started.append(self)

        def is_alive(self):
            return True

    monkeypatch.setattr(scan_queue.threading, 'Thread', FakeThread)

    scan_queue._ensure_worker(MagicMock())
    scan_queue._ensure_worker(MagicMock())

    assert len(started) == 1
    assert scan_queue._worker_thread is started[0]


def test_worker_reaps_stale_scans_on_start(monkeypatch, ran_jobs):
    reaped = []
    monkeypatch.setattr(scan_queue, '_reap', lambda app: reaped.append(app))
    fake = _ScriptedRedis([_Stop()])
    monkeypatch.setattr(scan_queue, 'get_blocking_redis_client', lambda _t: fake)
    app = MagicMock()

    with pytest.raises(_Stop):
        scan_queue._worker_loop(app)

    assert reaped == [app]
