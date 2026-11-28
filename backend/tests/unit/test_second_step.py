"""Codes count once, with Redis and without it."""
from unittest.mock import MagicMock

import pytest

from app.services import second_step


@pytest.fixture(autouse=True)
def nothing_used(monkeypatch):
    monkeypatch.setattr(second_step, '_used', {})


def test_a_code_counts_once_for_each_person():
    assert [second_step.first_use(person, '123456') for person in ('a', 'b', 'a')] == [True, True, False]
    assert not second_step.first_use('a', ' 123 456')


def test_it_is_forgotten_when_the_code_no_longer_works(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(second_step.time, 'monotonic', lambda: now[0])
    assert second_step.first_use('a', '123456')
    now[0] += second_step.REMEMBER_SECONDS + 1
    assert second_step.first_use('a', '123456')
    assert len(second_step._used) == 1


def test_every_process_knows_it_through_redis(monkeypatch):
    redis = MagicMock()
    redis.set.side_effect = [True, None]
    monkeypatch.setattr(second_step, 'get_redis_client', lambda: redis)
    assert [second_step.first_use('a', '123456') for _ in 'xx'] == [True, False]
    name = redis.set.call_args.args[0]
    assert '123456' not in name
    assert redis.set.call_args.kwargs == {'nx': True, 'ex': second_step.REMEMBER_SECONDS}


def test_it_still_works_while_redis_is_away(monkeypatch):
    redis = MagicMock()
    redis.set.side_effect = ConnectionError('gone')
    monkeypatch.setattr(second_step, 'get_redis_client', lambda: redis)
    assert [second_step.first_use('a', '123456') for _ in 'xx'] == [True, False]
