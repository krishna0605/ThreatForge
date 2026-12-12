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


def test_worker_keeps_using_redis_after_transient_error(work, ran_jobs):
    fake = work(_Redis(_job('after-timeout'), steps=[redis.exceptions.TimeoutError('Timeout reading from socket')]))
    assert ran_jobs == ['after-timeout']
    assert fake.left_behind == [] and scan_queue.STARTS + 'after-timeout' not in fake.values


def test_failing_job_does_not_kill_worker(monkeypatch, work, ran_jobs):
    def perform(job):
        if job['scan_id'] == 'bad':
            raise KeyError('scan_file_id')
        ran_jobs.append(job['scan_id'])

    monkeypatch.setattr('app.services.scan_runner.perform_scan_job', perform)
    fake = work(_Redis(_job('bad'), 'not json', '[]', _job('good')))

    assert ran_jobs == ['good']
    assert fake.left_behind == []


def test_local_jobs_are_served_alongside_redis(work, ran_jobs):
    scan_queue._local_queue.put(_job('local'))
    work(_Redis(_job('remote')))
    assert ran_jobs == ['local', 'remote']
    assert scan_queue._local_queue.unfinished_tasks == 0


class TestAfterARestart:
    """What happens to a scan whose worker stopped in the middle."""

    @pytest.fixture
    def status(self, monkeypatch):
        """The stored status of every scan. Giving up is noted in it."""
        stored = {}
        monkeypatch.setattr('app.services.scan_runner.is_finished', lambda scan_id: stored.get(scan_id) == 'completed')
        monkeypatch.setattr('app.services.scan_runner.give_up', lambda job: stored.update({job['scan_id']: 'failed'}))
        return stored

    def interrupted(self, *scan_ids, starts=1, alive=False):
        fake = _Redis(_job('waiting'))
        fake.lists[scan_queue.RUNNING + 'other'] = [json.dumps(_job(scan_id)) for scan_id in scan_ids]
        fake.values.update({scan_queue.STARTS + scan_id: starts for scan_id in scan_ids})
        if alive:
            fake.values[scan_queue.ALIVE + 'other'] = '1'
        return fake

    def test_a_worker_that_stops_properly_does_not_keep_its_scans(self, work, ran_jobs, status):
        fake = self.interrupted('lost', alive=True)
        own = scan_queue.ALIVE + scan_queue.WORKER_ID
        fake.values[own] = '1'
        scan_queue._say_goodbye(fake)
        assert own not in fake.values and scan_queue.ALIVE + 'other' in fake.values

    def test_it_is_scanned_again_before_the_others(self, work, ran_jobs, status):
        fake = work(self.interrupted('lost'))
        assert ran_jobs == ['lost again', 'waiting']
        assert fake.left_behind == [] and scan_queue.STARTS + 'lost' not in fake.values

    def test_a_worker_that_still_runs_keeps_its_scan(self, work, ran_jobs, status):
        fake = work(self.interrupted('running', alive=True))
        assert ran_jobs == ['waiting']
        assert fake.left_behind == [json.dumps(_job('running'))]

    def test_a_scan_that_had_just_finished_is_left_alone(self, work, ran_jobs, status):
        status['done'] = 'completed'
        assert work(self.interrupted('done')).left_behind == []
        assert ran_jobs == ['waiting']

    def test_a_file_that_stops_the_worker_twice_is_given_up(self, work, ran_jobs, status):
        assert work(self.interrupted('harmful', starts=2)).left_behind == []
        assert (ran_jobs, status) == (['waiting'], {'harmful': 'failed'})

    def test_a_lost_connection_does_not_lose_the_scan(self, monkeypatch, work, ran_jobs, status):
        """The scan is done, but Redis did not hear about it."""
        fake = _Redis(_job('first'))
        removing = fake.lrem

        def broken(*args):
            status['first'] = 'completed'
            fake.lrem = removing
            raise redis.exceptions.ConnectionError('gone')
        fake.lrem = broken
        monkeypatch.setattr(scan_queue, 'LOOK_FOR_LOST_SECONDS', 0)
        assert work(fake).left_behind == []
        assert ran_jobs == ['first']


def test_the_sign_of_life_is_renewed(monkeypatch):
    monkeypatch.setattr(scan_queue, 'RENEW_SECONDS', 0.01)
    stopped, seen = threading.Event(), []

    class Fake:
        def set(self, name, value, ex):
            seen.append((name, ex))
            if len(seen) == 1:
                raise redis.exceptions.TimeoutError('slow')  # must not end it
            stopped.set()

    scan_queue._keep_saying_alive(Fake(), stopped)
    assert seen == [(scan_queue.ALIVE + scan_queue.WORKER_ID, scan_queue.ALIVE_SECONDS)] * 2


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


def test_worker_reaps_stale_scans_on_start(monkeypatch, work, ran_jobs):
    reaped = []
    monkeypatch.setattr(scan_queue, '_reap', lambda app: reaped.append(app))
    work(_Redis())
    assert len(reaped) == 1
