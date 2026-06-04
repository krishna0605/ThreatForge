"""Redis-backed scan queue with in-process fallback worker."""
import json
import logging
import queue
import threading

from ..utils.redis_client import get_redis_client

logger = logging.getLogger('threatforge.scan_queue')

QUEUE_NAME = 'threatforge:scan_jobs'
_local_queue: queue.Queue[dict] = queue.Queue()
_worker_lock = threading.Lock()
_worker_started = False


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


def _ensure_worker(app):
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return
        worker = threading.Thread(target=_worker_loop, args=(app,), daemon=True)
        worker.start()
        _worker_started = True


def _worker_loop(app):
    from .scan_runner import perform_scan_job

    redis_client = get_redis_client()
    while True:
        job = None
        if redis_client:
            try:
                popped = redis_client.blpop(QUEUE_NAME, timeout=2)
                if popped:
                    _, raw_job = popped
                    job = json.loads(raw_job)
            except Exception as e:
                logger.warning("Redis scan queue read failed, falling back locally: %s", e)
                redis_client = None

        if job is None:
            try:
                job = _local_queue.get(timeout=2)
            except queue.Empty:
                continue

        with app.app_context():
            perform_scan_job(job)

        if not redis_client:
            _local_queue.task_done()
