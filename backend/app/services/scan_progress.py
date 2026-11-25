"""Which checks of a running scan are done.

Only for the page that waits for the result. The result itself never depends on it, so it is
kept in Redis for a while, or in memory when there is no Redis.
"""
import json
import logging

from ..utils.redis_client import get_redis_client
from .scan_checks import NAMES

logger = logging.getLogger('threatforge.scan_progress')

KEY = 'threatforge:scan_progress:'
KEEP_SECONDS = 3600
MOST_IN_MEMORY = 200

_in_memory: dict[str, dict[str, str]] = {}


def store(scan_id: str, states: dict[str, str]):
    redis_client = get_redis_client()
    if redis_client:
        try:
            redis_client.set(KEY + scan_id, json.dumps(states), ex=KEEP_SECONDS)
            return
        except Exception as error:
            logger.warning('The progress of a scan stays in memory: %s', error)
    _in_memory[scan_id] = states
    while len(_in_memory) > MOST_IN_MEMORY:
        _in_memory.pop(next(iter(_in_memory)))


def load(scan_id: str) -> list[dict]:
    """All checks in their usual order. The state is None while a check has not finished."""
    states = _in_memory.get(scan_id)
    redis_client = get_redis_client()
    if redis_client and not states:
        try:
            states = json.loads(redis_client.get(KEY + scan_id) or '{}')
        except Exception as error:
            logger.warning('The progress of a scan could not be read: %s', error)
    states = states or {}
    return [{'id': check_id, 'name': name, 'state': states.get(check_id)} for check_id, name in NAMES.items()]


def forget(scan_id: str):
    _in_memory.pop(scan_id, None)
    redis_client = get_redis_client()
    if redis_client:
        try:
            redis_client.delete(KEY + scan_id)
        except Exception as error:
            logger.warning('The progress of a scan could not be removed: %s', error)
