"""Notification endpoints: the list, and the choices kept in memory."""
from unittest.mock import MagicMock, patch

import pytest

from app.api import notifications_api
from app.services import notifications
from tests.fake_supabase import FakeSupabase

SUBSCRIPTION = {'endpoint': 'https://fcm.googleapis.com/fcm/send/abc', 'keys': {'p256dh': 'key', 'auth': 'secret'}}


class TestNotificationHistory:
    """Tests for /api/notifications"""

    @patch('app.api.notifications_api.supabase')
    def test_get_notifications(self, mock_sb, client, auth_headers):
        mock_sb.table.return_value.select.return_value.eq.return_value \
            .order.return_value.range.return_value.execute.return_value = MagicMock(data=[], count=0)
        response = client.get('/api/notifications', headers=auth_headers)
        assert response.status_code == 200

    @patch('app.api.notifications_api.supabase')
    def test_unread_count(self, mock_sb, client, auth_headers):
        mock_sb.table.return_value.select.return_value.eq.return_value \
            .eq.return_value.execute.return_value = MagicMock(count=5)
        response = client.get('/api/notifications/unread-count', headers=auth_headers)
        assert response.status_code == 200

    @patch('app.api.notifications_api.supabase')
    def test_mark_all_read(self, mock_sb, client, auth_headers):
        mock_sb.table.return_value.update.return_value.eq.return_value \
            .eq.return_value.execute.return_value = MagicMock()
        response = client.put('/api/notifications/read-all', json={}, headers=auth_headers)
        assert response.status_code == 200


@pytest.fixture
def database(monkeypatch):
    for name in ('RESEND_API_KEY', 'VAPID_PUBLIC_KEY', 'VAPID_PRIVATE_KEY'):
        monkeypatch.delenv(name, raising=False)
    fake = FakeSupabase()
    for module in (notifications, notifications_api):
        monkeypatch.setattr(module, 'supabase', fake)
    return fake


def test_choices_need_a_signed_in_person(client):
    assert client.get('/api/notifications/preferences').status_code == 401


def test_the_channels_of_this_server_are_named(client, database, auth_headers, monkeypatch):
    shown = client.get('/api/notifications/preferences', headers=auth_headers).get_json()
    assert (shown['email_ready'], shown['push_key'], shown['push_on']) == (False, None, False)
    monkeypatch.setenv('RESEND_API_KEY', 'key')
    monkeypatch.setenv('VAPID_PUBLIC_KEY', 'public')
    monkeypatch.setenv('VAPID_PRIVATE_KEY', 'private')
    shown = client.get('/api/notifications/preferences', headers=auth_headers).get_json()
    assert (shown['email_ready'], shown['push_key']) == (True, 'public')
    assert 'private' not in str(shown)


def test_one_choice_keeps_the_others(client, database, auth_headers):
    client.put('/api/notifications/preferences', json={'push_scan_updates': True}, headers=auth_headers)
    shown = client.put('/api/notifications/preferences', json={'email_threat_alerts': False}, headers=auth_headers)
    assert shown.get_json()['push_scan_updates'] is True
    assert database.rows('notification_preferences')[0]['email_threat_alerts'] is False
    assert len(database.rows('notification_preferences')) == 1


def test_a_browser_can_be_added_and_removed(client, database, auth_headers):
    added = client.put('/api/notifications/push', json={'subscription': SUBSCRIPTION}, headers=auth_headers).get_json()
    assert added['push_on'] and 'fcm' not in str(added)
    assert database.rows('notification_preferences')[0]['push_subscription'] == SUBSCRIPTION
    assert not client.delete('/api/notifications/push', headers=auth_headers).get_json()['push_on']


@pytest.mark.parametrize('address', [
    'http://fcm.googleapis.com/x', 'https://169.254.169.254/x', 'https://fcm.googleapis.com.example.com/x', 'nonsense',
])
def test_messages_only_go_to_known_push_services(client, database, auth_headers, address):
    answer = client.put('/api/notifications/push', json={'subscription': {**SUBSCRIPTION, 'endpoint': address}},
                        headers=auth_headers)
    assert answer.status_code == 400


def test_a_test_message_says_which_channels_worked(client, database, auth_headers):
    answer = client.post('/api/notifications/test', headers=auth_headers).get_json()
    assert answer == {'sent': {'email': False, 'push': False}}
    assert database.rows('notifications')[0]['title'] == 'Test message'
