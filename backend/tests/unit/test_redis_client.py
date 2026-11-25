"""Redis is a help, not a condition. When it is gone, nobody waits for it."""
import pytest
import redis

from app.utils import redis_client as module


def test_a_lost_connection_is_not_tried_again_at_once(monkeypatch):
    now, tries = [1000.0], []
    monkeypatch.setattr(module.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(module.PatientRedis, 'resting_until', 0.0)

    def ask(self, *args, **options):
        tries.append(args)
        if len(tries) == 1:
            raise redis.exceptions.ConnectionError('Name or service not known')
        return b'PONG'
    monkeypatch.setattr(redis.Redis, 'execute_command', ask)
    client = module.PatientRedis()

    for _ in range(5):
        with pytest.raises(redis.exceptions.ConnectionError):
            client.ping()
    assert len(tries) == 1

    now[0] += module.REST_SECONDS + 1
    assert client.ping() == b'PONG'
    assert client.ping() == b'PONG'
