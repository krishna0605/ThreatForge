"""Sending emails, and what counts when nothing was chosen."""
from unittest.mock import MagicMock, patch

import pytest

from app.services import notifications
from tests.fake_supabase import FakeSupabase


@pytest.mark.parametrize('stored, alerts', [([], True), ([{'user_id': 'user-1', 'email_threat_alerts': False}], False)])
def test_preferences_fall_back_to_the_defaults(monkeypatch, stored, alerts):
    monkeypatch.setattr(notifications, 'supabase', FakeSupabase(notification_preferences=stored))
    chosen = notifications.preferences('user-1')
    assert (chosen['email_threat_alerts'], chosen['push_critical_alerts']) == (alerts, True)


def test_preferences_fall_back_when_the_database_is_away(monkeypatch):
    monkeypatch.setattr(notifications, 'supabase', MagicMock(table=MagicMock(side_effect=ConnectionError)))
    assert notifications.preferences('user-1')['email_threat_alerts'] is True


def test_nothing_is_sent_without_a_mail_service(monkeypatch):
    monkeypatch.delenv('RESEND_API_KEY', raising=False)
    assert notifications._send_email('user@example.com', 'Subject', '<p>Body</p>') is False


def test_emails_go_through_the_mail_service(monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'test-key')
    service = MagicMock()
    with patch.dict('sys.modules', {'resend': service}):
        assert notifications._send_email('user@example.com', 'Subject', '<p>Body</p>') is True
    assert service.Emails.send.call_args.args[0]['to'] == ['user@example.com']


@pytest.mark.parametrize('public, private, key', [('pub', 'priv', 'pub'), ('pub', '', None), ('', 'priv', None)])
def test_push_needs_both_halves_of_the_key(monkeypatch, public, private, key):
    monkeypatch.setenv('VAPID_PUBLIC_KEY', public)
    monkeypatch.setenv('VAPID_PRIVATE_KEY', private)
    assert notifications.push_key() == key
