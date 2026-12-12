from datetime import datetime, timezone

import pytest

from app.services import notifications, weekly
from tests.fake_supabase import FakeSupabase

MONDAY = datetime(2026, 12, 14, 3, 5, tzinfo=timezone.utc)


class Memory(dict):
    def set(self, name, value, nx, ex):
        assert nx and ex > 7 * 86400
        return None if name in self else not self.update({name: value})


@pytest.fixture
def sent(monkeypatch):
    people = []
    monkeypatch.setattr(weekly, 'supabase', FakeSupabase(notification_preferences=[
        {'user_id': 'anna', 'email_weekly_digest': True},
        {'user_id': 'ben', 'email_weekly_digest': False},
        {'user_id': 'cleo', 'email_weekly_digest': True},
    ]))
    monkeypatch.setattr(weekly, 'PAUSE_SECONDS', 0)
    monkeypatch.setenv('RESEND_API_KEY', 'test-key')
    monkeypatch.setattr(notifications, 'send_weekly_digest', lambda user_id: not people.append(user_id))
    return people


def test_everyone_who_asked_gets_it_once_a_week(sent):
    memory = Memory()
    assert weekly.send_summaries(memory, MONDAY) == 2
    assert weekly.send_summaries(memory, MONDAY.replace(hour=9)) == 0
    assert sent == ['anna', 'cleo']
    assert weekly.send_summaries(memory, MONDAY.replace(day=21)) == 2


@pytest.mark.parametrize('moment', [MONDAY.replace(hour=2), MONDAY.replace(day=15), MONDAY.replace(day=13)])
def test_only_on_monday_mornings(sent, moment):
    assert weekly.send_summaries(Memory(), moment) == 0 and sent == []


def test_nobody_is_marked_while_email_is_not_set_up(sent, monkeypatch):
    memory = Memory()
    monkeypatch.delenv('RESEND_API_KEY')
    assert weekly.send_summaries(memory, MONDAY) == 0 and memory == {}
