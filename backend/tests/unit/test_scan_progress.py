"""Which checks are done while a scan runs."""
import pytest

from app.services import scan_progress
from app.services.scan_checks import NAMES


class Redis(dict):
    broken = False

    def set(self, name, value, ex):
        if self.broken:
            raise ConnectionError('gone')
        self[name] = value
        assert ex == scan_progress.KEEP_SECONDS

    def get(self, name):
        if self.broken:
            raise ConnectionError('gone')
        return super().get(name)

    def delete(self, name):
        self.pop(name, None)


@pytest.fixture(params=['redis', 'memory'])
def redis(request, monkeypatch):
    fake = Redis() if request.param == 'redis' else None
    monkeypatch.setattr(scan_progress, 'get_redis_client', lambda: fake)
    monkeypatch.setattr(scan_progress, '_in_memory', {})
    return fake


def states(scan_id):
    return {check['id']: check['state'] for check in scan_progress.load(scan_id) if check['state']}


def test_progress_is_kept_until_the_scan_ends(redis):
    assert [check['id'] for check in scan_progress.load('a')] == list(NAMES)
    scan_progress.store('a', {'file': 'clear'})
    scan_progress.store('a', {'file': 'clear', 'rules': 'found'})
    assert (states('a'), states('b')) == ({'file': 'clear', 'rules': 'found'}, {})
    scan_progress.forget('a')
    assert states('a') == {}


def test_memory_does_not_grow_forever(monkeypatch):
    monkeypatch.setattr(scan_progress, 'get_redis_client', lambda: None)
    monkeypatch.setattr(scan_progress, '_in_memory', {})
    for number in range(scan_progress.MOST_IN_MEMORY + 5):
        scan_progress.store(str(number), {'file': 'clear'})
    assert len(scan_progress._in_memory) == scan_progress.MOST_IN_MEMORY and states('0') == {}


def test_progress_stays_in_memory_while_redis_is_gone(monkeypatch):
    fake = Redis()
    fake.broken = True
    monkeypatch.setattr(scan_progress, 'get_redis_client', lambda: fake)
    assert states('a') == {}
    scan_progress.store('a', {'file': 'clear'})
    assert states('a') == {'file': 'clear'}
    scan_progress.forget('a')
    assert states('a') == {}
