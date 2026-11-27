"""Password, second step, sessions, allowlist, API keys and activity, against rows kept in memory."""
import io
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pyotp
import pytest
from cryptography.fernet import Fernet
from flask_jwt_extended import create_access_token, create_refresh_token

from app.api import auth, scans, security
from app.services import activity, allowlist, api_keys, scan_results, scan_search
from tests.conftest import TEST_USER, TEST_USER_ID
from tests.fake_supabase import FakeSupabase

HERE, LAPTOP, PHONE = '127.0.0.1', str(uuid.UUID(int=1)), str(uuid.UUID(int=2))
CHROME = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0 Safari/537.36'


def session(session_id, name, last_active, **values):
    return {'id': session_id, 'user_id': TEST_USER_ID, 'token_jti': name, 'browser': 'Chrome', 'os': 'Windows',
            'ip_address': HERE, 'is_revoked': False, 'last_active_at': last_active, 'created_at': last_active, **values}


@pytest.fixture
def database(monkeypatch):
    monkeypatch.setenv('ENCRYPTION_KEY', Fernet.generate_key().decode())
    fake = FakeSupabase(
        profiles=[{**TEST_USER, 'mfa_secret': None, 'recovery_codes': None}],
        user_sessions=[
            session(LAPTOP, 'laptop', '2026-12-02T10:00:00+00:00'),
            session(PHONE, 'phone', '2026-12-03T10:00:00+00:00', os='Android'),
            session(str(uuid.UUID(int=3)), 'someone', '2026-12-03T10:00:00+00:00', user_id='someone else'),
        ])
    fake.auth = MagicMock()
    for module in (activity, allowlist, api_keys, auth, scan_results, scan_search, scans, security):
        monkeypatch.setattr(module, 'supabase', fake)
    monkeypatch.setattr(security, 'user_auth', MagicMock())
    monkeypatch.setattr(security, 'revoke_token', MagicMock())
    return fake


@pytest.fixture
def signed_in(app):
    with app.app_context():
        token = create_access_token(identity=TEST_USER_ID, additional_claims={'sid': 'laptop'})
    return {'Authorization': f'Bearer {token}'}


def recorded(database):
    return [row['action'] for row in database.rows('audit_logs')]


@pytest.mark.parametrize('method, path', [
    ('put', '/auth/change-password'), ('post', '/auth/mfa/disable'), ('get', '/security/sessions'),
    ('delete', '/security/sessions'), ('get', '/security/preferences'), ('get', '/security/allowlist'),
    ('get', '/security/activity'), ('get', '/api-keys'), ('post', '/api-keys'),
])
def test_settings_need_a_signed_in_person(client, database, method, path):
    assert getattr(client, method)(f'/api{path}', json={}).status_code == 401


class TestPassword:
    WANTED = {'current_password': 'old password', 'new_password': 'a longer new one'}

    def test_changing_it_signs_out_the_other_devices(self, client, database, signed_in):
        answer = client.put('/api/auth/change-password', json=self.WANTED, headers=signed_in)
        assert answer.status_code == 200
        assert answer.get_json()['signed_out'] == 1
        database.auth.admin.update_user_by_id.assert_called_once_with(TEST_USER_ID, {'password': 'a longer new one'})
        assert [row['is_revoked'] for row in database.rows('user_sessions')] == [False, True, False]
        security.revoke_token.assert_called_once_with('phone')
        assert recorded(database) == ['password_changed']

    def test_a_wrong_current_password_does_not_end_the_session(self, client, database, signed_in):
        security.user_auth.return_value.sign_in_with_password.side_effect = Exception('no')
        answer = client.put('/api/auth/change-password', json=self.WANTED, headers=signed_in)
        assert answer.status_code == 400
        database.auth.admin.update_user_by_id.assert_not_called()

    @pytest.mark.parametrize('new', ['short', 'old password'])
    def test_unsuitable_new_passwords_are_refused(self, client, database, signed_in, new):
        answer = client.put('/api/auth/change-password', json={**self.WANTED, 'new_password': new}, headers=signed_in)
        assert answer.status_code == 400


class TestSecondStep:
    def turn_on(self, client, signed_in):
        shown = client.post('/api/auth/mfa/enroll', headers=signed_in).get_json()['data']
        code = pyotp.TOTP(shown['secret']).now()
        assert client.post('/api/auth/mfa/verify', json={'totp_code': code}, headers=signed_in).status_code == 200
        return shown

    def test_it_is_on_only_after_a_correct_code(self, client, database, signed_in):
        client.post('/api/auth/mfa/enroll', headers=signed_in)
        answer = client.post('/api/auth/mfa/verify', json={'totp_code': 'abcdef'}, headers=signed_in)
        assert answer.status_code == 400
        assert not database.rows('profiles')[0]['mfa_enabled']
        self.turn_on(client, signed_in)
        assert database.rows('profiles')[0]['mfa_enabled']
        assert client.get('/api/auth/me', headers=signed_in).get_json()['data']['recovery_codes_left'] == 10

    def test_setting_it_up_again_cannot_replace_a_working_one(self, client, database, signed_in):
        self.turn_on(client, signed_in)
        kept = database.rows('profiles')[0]['mfa_secret']
        assert client.post('/api/auth/mfa/enroll', headers=signed_in).status_code == 409
        assert database.rows('profiles')[0]['mfa_secret'] == kept

    def test_a_recovery_code_can_turn_it_off(self, client, database, signed_in):
        code = self.turn_on(client, signed_in)['recovery_codes'][3]
        wrong = client.post('/api/auth/mfa/disable', json={'totp_code': '000000000000'}, headers=signed_in)
        assert wrong.status_code == 400
        assert client.post('/api/auth/mfa/disable', json={'totp_code': code}, headers=signed_in).status_code == 200
        profile = database.rows('profiles')[0]
        assert (profile['mfa_enabled'], profile['mfa_secret'], profile['recovery_codes']) == (False, None, None)
        assert recorded(database) == ['mfa_enabled', 'mfa_disabled']


class TestSessions:
    def test_the_list_marks_this_device(self, client, database, signed_in):
        found = client.get('/api/security/sessions', headers=signed_in).get_json()['sessions']
        assert [(item['os'], item['is_current']) for item in found] == [('Android', False), ('Windows', True)]
        assert 'token_jti' not in found[0]

    def test_one_device_can_be_signed_out(self, client, database, signed_in):
        assert client.delete(f'/api/security/sessions/{PHONE}', headers=signed_in).status_code == 200
        security.revoke_token.assert_called_once_with('phone')
        assert client.delete(f'/api/security/sessions/{PHONE}', headers=signed_in).status_code == 404

    def test_this_device_and_those_of_others_stay(self, client, database, signed_in):
        assert client.delete(f'/api/security/sessions/{LAPTOP}', headers=signed_in).status_code == 400
        assert client.delete(f'/api/security/sessions/{uuid.UUID(int=3)}', headers=signed_in).status_code == 404
        assert client.delete('/api/security/sessions', headers=signed_in).get_json()['signed_out'] == 1
        assert [row['is_revoked'] for row in database.rows('user_sessions')] == [False, True, False]

    def test_refreshing_notes_that_the_device_is_in_use(self, app, client, database):
        with app.app_context():
            token = create_refresh_token(identity=TEST_USER_ID, additional_claims={'sid': 'laptop'})
        assert client.post('/api/auth/refresh', headers={'Authorization': f'Bearer {token}'}).status_code == 200
        assert database.rows('user_sessions')[0]['last_active_at'] > '2026-12-03'

    @pytest.mark.parametrize('text, browser, system', [
        (CHROME, 'Chrome', 'Windows'),
        (CHROME + ' Edg/143.0', 'Edge', 'Windows'),
        ('Mozilla/5.0 (Linux; Android 16; Pixel 9) Chrome/143.0 Mobile Safari/537.36', 'Chrome', 'Android'),
        ('Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Version/26.0 Safari/604.1', 'Safari', 'iPhone'),
        ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:145.0) Gecko/20100101 Firefox/145.0', 'Firefox', 'macOS'),
        ('', 'Unknown browser', 'unknown system'),
    ])
    def test_browsers_and_systems_are_told_apart(self, text, browser, system):
        assert security.parse_user_agent(text) == {'browser': browser, 'os': system}


class TestPreferences:
    def test_nothing_is_on_until_someone_asks(self, client, database, signed_in):
        assert client.get('/api/security/preferences', headers=signed_in).get_json() == security.DEFAULTS

    def test_one_change_keeps_the_others(self, client, database, signed_in):
        client.put('/api/security/preferences', json={'session_timeout_minutes': 60}, headers=signed_in)
        answer = client.put('/api/security/preferences', json={'session_timeout_enabled': True}, headers=signed_in)
        assert answer.get_json() == {
            'session_timeout_enabled': True, 'session_timeout_minutes': 60, 'ip_whitelist_enabled': False,
            'google_second_step': False}
        assert len(database.rows('security_preferences')) == 1

    def test_unknown_lengths_are_refused(self, client, database, signed_in):
        answer = client.put('/api/security/preferences', json={'session_timeout_minutes': 7}, headers=signed_in)
        assert answer.status_code == 400


class TestAllowlist:
    def add(self, client, signed_in, network):
        return client.post('/api/security/allowlist', json={'network': network, 'label': ' Office '}, headers=signed_in)

    def switch(self, client, signed_in, on):
        return client.put('/api/security/preferences', json={'ip_whitelist_enabled': on}, headers=signed_in)

    def test_networks_are_checked_and_tidied(self, client, database, signed_in):
        entry = self.add(client, signed_in, '192.0.2.7/24').get_json()['entry']
        assert (entry['cidr_range'], entry['label']) == ('192.0.2.0/24', 'Office')
        assert self.add(client, signed_in, '192.0.2.0/24').status_code == 400
        assert self.add(client, signed_in, 'my house').status_code == 400
        assert self.add(client, signed_in, '2001:db8::1').get_json()['entry']['cidr_range'] == '2001:db8::1/128'

    def test_nobody_can_lock_themselves_out(self, client, database, signed_in):
        self.add(client, signed_in, '192.0.2.0/24')
        assert self.switch(client, signed_in, True).status_code == 400
        mine = self.add(client, signed_in, HERE).get_json()['entry']
        assert self.switch(client, signed_in, True).status_code == 200
        assert client.delete(f"/api/security/allowlist/{mine['id']}", headers=signed_in).status_code == 400
        assert self.switch(client, signed_in, False).status_code == 200
        assert client.delete(f"/api/security/allowlist/{mine['id']}", headers=signed_in).status_code == 200
        state = client.get('/api/security/allowlist', headers=signed_in).get_json()
        assert (state['enabled'], state['covers_you'], len(state['entries'])) == (False, False, 1)

    @pytest.mark.parametrize('address, status', [('192.0.2.9', 200), ('::ffff:192.0.2.9', 200), ('198.51.100.1', 403)])
    def test_it_decides_where_a_sign_in_may_come_from(self, client, database, monkeypatch, address, status):
        database.rows('ip_whitelist').append({'id': 'a', 'user_id': TEST_USER_ID, 'cidr_range': '192.0.2.0/24'})
        database.rows('security_preferences').append({'user_id': TEST_USER_ID, 'ip_whitelist_enabled': True})
        user = MagicMock(user=MagicMock(id=TEST_USER_ID))
        monkeypatch.setattr(auth, 'user_auth', lambda: MagicMock(
            sign_in_with_password=MagicMock(return_value=user)))
        monkeypatch.setattr(auth, 'record_sign_in', MagicMock())
        answer = client.post('/api/auth/login', json={'email': TEST_USER['email'], 'password': 'right'},
                             environ_base={'REMOTE_ADDR': address})
        assert answer.status_code == status
        assert ('access_token' in str(answer.get_json())) == (status == 200)
        assert recorded(database) == ([] if status == 200 else ['login_refused'])


class TestApiKeys:
    def create(self, client, signed_in, **wanted):
        answer = client.post('/api/api-keys', json={'label': 'Build server', **wanted}, headers=signed_in)
        assert answer.status_code == 201
        return answer.get_json()['key']

    def test_the_secret_is_shown_once_and_never_stored(self, client, database, signed_in):
        key = self.create(client, signed_in, expires_in_days=30)
        assert key['secret'].startswith(key['key_prefix'])
        assert key['secret'] not in str(database.tables)
        listed = client.get('/api/api-keys', headers=signed_in).get_json()['keys']
        assert [set(item) & {'secret', 'key_hash'} for item in listed] and 'secret' not in listed[0]
        assert recorded(database) == ['api_key_created']

    def test_five_keys_are_enough(self, client, database, signed_in):
        for _ in range(5):
            self.create(client, signed_in)
        assert client.post('/api/api-keys', json={'label': 'One more'}, headers=signed_in).status_code == 400

    def test_a_program_can_read_scans_with_a_key(self, client, database, signed_in):
        database.rows('scans').extend([
            {'id': 'mine', 'user_id': TEST_USER_ID, 'status': 'completed', 'created_at': '2026-12-01T10:00:00+00:00'},
            {'id': 'theirs', 'user_id': 'someone else', 'status': 'completed', 'created_at': '2026-12-01T10:00:00+00:00'},
        ])
        headers = {'X-API-Key': self.create(client, signed_in)['secret']}
        found = client.get('/api/scans', headers=headers)
        assert [scan['id'] for scan in found.get_json()['scans']] == ['mine']
        assert client.get('/api/scans/theirs', headers=headers).status_code == 404
        assert database.rows('api_keys')[0]['last_used_at']
        # A missing file is the first thing the upload complains about, so the key was accepted.
        assert client.post('/api/scans', data={'other': (io.BytesIO(b''), 'x')}, headers=headers).status_code == 400

    def test_a_key_opens_nothing_else(self, client, database, signed_in):
        headers = {'X-API-Key': self.create(client, signed_in)['secret']}
        for path in ('/auth/me', '/security/sessions', '/api-keys', '/rules', '/dashboard/overview'):
            assert client.get(f'/api{path}', headers=headers).status_code == 401, path

    def test_wrong_deleted_and_expired_keys_are_refused(self, client, database, signed_in):
        key = self.create(client, signed_in, expires_in_days=1)
        headers = {'X-API-Key': key['secret']}
        assert client.get('/api/scans', headers={'X-API-Key': 'tf_sk_guess'}).status_code == 401
        assert client.get('/api/scans', headers={**signed_in, 'X-API-Key': ''}).status_code == 401
        database.rows('api_keys')[0]['expires_at'] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        assert client.get('/api/scans', headers=headers).status_code == 401
        database.rows('api_keys')[0]['expires_at'] = None
        assert client.get('/api/scans', headers=headers).status_code == 200
        assert client.delete(f"/api/api-keys/{key['id']}", headers=signed_in).status_code == 200
        assert client.get('/api/scans', headers=headers).status_code == 401

    def test_the_allowlist_also_covers_keys(self, client, database, signed_in):
        headers = {'X-API-Key': self.create(client, signed_in)['secret']}
        database.rows('ip_whitelist').append({'id': 'a', 'user_id': TEST_USER_ID, 'cidr_range': '192.0.2.0/24'})
        database.rows('security_preferences').append({'user_id': TEST_USER_ID, 'ip_whitelist_enabled': True})
        assert client.get('/api/scans', headers=headers).status_code == 403


def test_activity_joins_both_records_and_continues_where_it_stopped(client, database, signed_in):
    for minute in range(60):
        name, details = ('audit_logs', 'details') if minute % 2 else ('activity_logs', 'metadata')
        database.rows(name).append({'id': str(minute), 'user_id': TEST_USER_ID, 'action': f'action {minute}',
                                    details: {'minute': minute}, 'created_at': f'2026-12-01T10:{minute:02}:00+00:00'})
    seen, before = [], ''
    while before is not None:
        query = {'before': before} if before else {}
        page = client.get('/api/security/activity', query_string=query, headers=signed_in).get_json()
        seen += [entry['details']['minute'] for entry in page['entries']]
        before = page['next']
    assert seen == list(range(59, -1, -1))
    assert client.get('/api/security/activity?before=yesterday', headers=signed_in).status_code == 400
