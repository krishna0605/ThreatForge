"""Redis-backed scan queue with in-process fallback worker.

A worker moves a job from the queue to a list of its own and removes it when the scan is done.
When a worker stops in the middle of a scan, another one finds the job in that list and puts it
back, so a restart never loses a scan.
"""
import atexit
import json
import logging
import queue
import threading
import time
import uuid

from ..utils.redis_client import get_blocking_redis_client, get_redis_client
from .weekly import keep_sending

logger = logging.getLogger('threatforge.scan_queue')

QUEUE_NAME = 'threatforge:scan_jobs'
BLOCK_TIMEOUT_SECONDS = 2
REDIS_RETRY_DELAY_SECONDS = 5
REAP_INTERVAL_SECONDS = 300

RUNNING = 'threatforge:scan_running:'  # one list per worker
ALIVE = 'threatforge:scan_worker:'     # one entry per worker, which it keeps renewing
STARTS = 'threatforge:scan_starts:'    # how often a scan was started
ALIVE_SECONDS = 30
RENEW_SECONDS = 10
LOOK_FOR_LOST_SECONDS = 15
MOST_STARTS = 2  # a file that stops the worker twice is not tried again
WORKER_ID = uuid.uuid4().hex

_local_queue: queue.Queue[dict] = queue.Queue()
_worker_lock = threading.Lock()
_worker_thread: threading.Thread | None = None


def enqueue_scan_job(job: dict, app):
    """Enqueue a scan job and ensure a background worker is running."""
    redis_client = get_redis_client()
    if redis_client:
        try:
            redis_client.rpush(QUEUE_NAME, json.dumps(job))
        except Exception as e:
            logger.warning("Redis queue unavailable, using local queue: %s", e)
            _local_queue.put(job)
    else:
        _local_queue.put(job)

    _ensure_worker(app)


def start_worker(app):
    """Start the worker at app boot so jobs left in Redis and stale scans are handled."""
    _ensure_worker(app)


def _ensure_worker(app):
    """Start the worker thread, or restart it if it has died."""
    global _worker_thread
    with _worker_lock:
        if _worker_thread is not None and _worker_thread.is_alive():
            return
        _worker_thread = threading.Thread(target=_worker_loop, args=(app,), daemon=True)
        _worker_thread.start()


def _say_alive(redis_client):
    redis_client.set(ALIVE + WORKER_ID, '1', ex=ALIVE_SECONDS)


def _keep_saying_alive(redis_client, stopped: threading.Event):
    while not stopped.wait(RENEW_SECONDS):
        try:
            _say_alive(redis_client)
        except Exception as error:
            logger.warning("Redis did not take the sign of life of this worker: %s", error)


def _say_goodbye(redis_client):
    """Let the next worker take over an open scan at once, not only when the sign of life runs out."""
    try:
        redis_client.delete(ALIVE + WORKER_ID)
    except Exception as error:
        logger.warning("Redis did not hear that this worker stops: %s", error)


def _bring_back_lost_jobs(redis_client) -> int:
    """Put jobs of workers that stopped back to the front of the queue. Returns how many.

    This worker is between two scans when it looks, so a job in its own list was left there by a
    broken connection.
    """
    found = 0
    for name in redis_client.scan_iter(f'{RUNNING}*'):
        worker = name.removeprefix(RUNNING)
        if worker != WORKER_ID and redis_client.exists(ALIVE + worker):
            continue
        # Moving is one step in Redis, so two workers can never bring back the same job.
        while redis_client.lmove(name, QUEUE_NAME, 'RIGHT', 'LEFT'):
            found += 1
    if found:
        logger.warning("Brought back %d scan(s) of a worker that stopped", found)
    return found


def _run_redis_job(app, redis_client) -> None:
    """Wait briefly for a job in Redis, and run it."""
    raw_job = redis_client.blmove(QUEUE_NAME, RUNNING + WORKER_ID, BLOCK_TIMEOUT_SECONDS, 'LEFT', 'RIGHT')
    if not raw_job:
        return
    try:
        job = json.loads(raw_job)
        scan_id = job['scan_id']
    except (TypeError, ValueError, KeyError):
        logger.error("Discarding malformed scan job from Redis: %r", raw_job)
        redis_client.lrem(RUNNING + WORKER_ID, 1, raw_job)
        return

    starts = redis_client.incr(STARTS + scan_id)
    redis_client.expire(STARTS + scan_id, 86400)
    if starts == 1:
        _run_job(app, job)
    else:
        _run_again(app, job, starts)
    redis_client.lrem(RUNNING + WORKER_ID, 1, raw_job)
    redis_client.delete(STARTS + scan_id)


def _run_job(app, job: dict):
    from .scan_runner import perform_scan_job

    try:
        with app.app_context():
            perform_scan_job(job)
    except Exception:
        # Never let one bad job kill the worker thread.
        logger.exception("Scan job failed: %s", job.get('scan_id') if isinstance(job, dict) else job)


def _run_again(app, job: dict, starts: int):
    """Go on with a scan that was interrupted."""
    from .scan_runner import give_up, is_finished

    with app.app_context():
        if is_finished(job['scan_id']):
            return
        if starts > MOST_STARTS:
            logger.error("Scan %s stopped the worker %d times and is given up", job['scan_id'], MOST_STARTS)
            give_up(job)
            return
    # A part of its findings may be stored already. "retry" replaces them.
    _run_job(app, {**job, 'retry': True})


def _reap(app):
    from .scan_reaper import reap_stale_scans, remove_old_uploads

    try:
        with app.app_context():
            reap_stale_scans()
            remove_old_uploads(app.config.get('UPLOAD_FOLDER'))
    except Exception:
        logger.exception("Stale scan reaping failed")


def _worker_loop(app):
    redis_client = get_blocking_redis_client(BLOCK_TIMEOUT_SECONDS)
    stopped = threading.Event()
    if redis_client is not None:
        threading.Thread(target=_keep_saying_alive, args=(redis_client, stopped), daemon=True).start()
        atexit.register(_say_goodbye, redis_client)
        threading.Thread(target=keep_sending, args=(app, redis_client, stopped), daemon=True).start()
    try:
        _work(app, redis_client)
    finally:
        stopped.set()


def _work(app, redis_client):
    redis_retry_at = 0.0
    next_reap_at = 0.0
    next_look_at = 0.0

    while True:
        if time.monotonic() >= next_reap_at:
            _reap(app)
            next_reap_at = time.monotonic() + REAP_INTERVAL_SECONDS

        use_redis = redis_client is not None and time.monotonic() >= redis_retry_at
        # Jobs land in the local queue only when Redis is absent or rpush failed.
        try:
            local_job = _local_queue.get(timeout=0 if use_redis else BLOCK_TIMEOUT_SECONDS)
        except queue.Empty:
            local_job = None
        if local_job is not None:
            try:
                _run_job(app, local_job)
            finally:
                _local_queue.task_done()
            continue
        if not use_redis:
            continue

        try:
            if time.monotonic() >= next_look_at:
                _say_alive(redis_client)
                _bring_back_lost_jobs(redis_client)
                next_look_at = time.monotonic() + LOOK_FOR_LOST_SECONDS
            _run_redis_job(app, redis_client)
        except Exception as e:
            # Transient Redis failure: keep serving the local queue and retry later
            # instead of abandoning Redis (where other requests keep pushing jobs).
            logger.warning("Redis scan queue read failed, retrying in %ss: %s", REDIS_RETRY_DELAY_SECONDS, e)
            redis_retry_at = time.monotonic() + REDIS_RETRY_DELAY_SECONDS
