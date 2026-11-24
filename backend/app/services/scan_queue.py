"""Redis-backed scan queue with in-process fallback worker.

A worker moves a job from the queue to a list of its own and removes it when the scan is done.
When a worker stops in the middle of a scan, another one finds the job in that list and puts it
back, so a restart never loses a scan.
"""
import json
import logging
import queue
import threading
import time
import uuid

from ..utils.redis_client import get_blocking_redis_client, get_redis_client

logger = logging.getLogger('threatforge.scan_queue')

QUEUE_NAME = 'threatforge:scan_jobs'
BLOCK_TIMEOUT_SECONDS = 2
REDIS_RETRY_DELAY_SECONDS = 5
REAP_INTERVAL_SECONDS = 300

RUNNING = 'threatforge:scan_running:'  # one list per worker
ALIVE = 'threatforge:scan_worker:'     # one entry per worker, which it keeps renewing
STARTS = 'threatforge:scan_starts:'    # how often a scan was started
ALIVE_SECONDS = 45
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


def _pop_redis_job(redis_client):
    """Block briefly for a Redis job. Returns the job dict or None."""
    popped = redis_client.blpop(QUEUE_NAME, timeout=BLOCK_TIMEOUT_SECONDS)
    if not popped:
        return None
    _, raw_job = popped
    try:
        return json.loads(raw_job)
    except (TypeError, ValueError):
        logger.error("Discarding malformed scan job from Redis: %r", raw_job)
        return None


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

        if redis_client is None or time.monotonic() < redis_retry_at:
            try:
                local_job = _local_queue.get(timeout=BLOCK_TIMEOUT_SECONDS)
            except queue.Empty:
                continue
            try:
                _run_job(app, local_job)
            finally:
                _local_queue.task_done()
            continue

        try:
            job = _pop_redis_job(redis_client)
        except Exception as e:
            # Transient Redis failure: keep serving the local queue and retry later
            # instead of abandoning Redis (where other requests keep pushing jobs).
            logger.warning("Redis scan queue read failed, retrying in %ss: %s", REDIS_RETRY_DELAY_SECONDS, e)
            redis_retry_at = time.monotonic() + REDIS_RETRY_DELAY_SECONDS
            continue

        if job is not None:
            _run_job(app, job)
