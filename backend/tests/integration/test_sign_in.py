"""Signing in with a password, a code or Google, against a stand-in for Supabase."""
import base64
import json

import httpx
import pyotp
import pytest
from cryptography.fernet import Fernet
from flask_jwt_extended import create_access_token, decode_token

from app.api import auth
from app.services import accounts, activity, second_step, sessions
from tests.conftest import TEST_USER, TEST_USER_EMAIL, TEST_USER_ID
from tests.fake_supabase import FakeSupabase

PASSWORD = 'a long enough one'
NEW = '87654321-4321-8765-4321-876543218765'
WAITING = {'user_id': TEST_USER_ID, 'token_jti': 'phone', 'is_revoked': False, 'last_active_at': '2026-12-03T10:00:00Z'}


def token(sub=TEST_USER_ID, methods=('oauth',), providers=('google',)):
    """Looks like a token from Supabase. The stand-in accepts every one of this shape."""
    said = {'sub': sub, 'amr': [{'method': method, 'timestamp': 1} for method in methods],
            'app_metadata': {'provider': 'email', 'providers': list(providers)}}
    return f"head.{base64.urlsafe_b64encode(json.dumps(said).encode()).decode().rstrip('=')}.signature"


class Supabase:
    """Answers like the sign-in service of Supabase."""

    def __init__(self):
        self.asked, self.outage, self.refusal = [], None, None

    def __call__(self, request):
        path, sent = request.url.path.removeprefix('/auth/v1/'), json.loads(request.content or '{}')
        self.asked.append((request.method, path))
        if self.outage:
            raise self.outage
        if self.refusal:
            return httpx.Response(**self.refusal)
        if path == 'token':
            right = sent == {'email': TEST_USER_EMAIL, 'password': PASSWORD}
            return httpx.Response(200, json={'user': {'id': TEST_USER_ID}}) if right \
                else httpx.Response(400, json={'code': 400, 'msg': 'Invalid login credentials'})
        said = accounts.claims(request.headers['Authorization'].removeprefix('Bearer '))
        if not said:
            return httpx.Response(403, json={'msg': 'invalid JWT'})
        return httpx.Response(200, json={
            'id': said['sub'], 'email': 'new@example.com', 'user_metadata': {'full_name': 'New Person'}})


@pytest.fixture
def service(monkeypatch):
    stand_in = Supabase()
    monkeypatch.setenv('SUPABASE_URL', 'http://supabase.test')
    monkeypatch.setattr(accounts, '_auth', httpx.Client(transport=httpx.MockTransport(stand_in)))
    return stand_in


@pytest.fixture
def database(monkeypatch, service):
    monkeypatch.setenv('ENCRYPTION_KEY', Fernet.generate_key().decode())
    fake = FakeSupabase(profiles=[{**TEST_USER, 'mfa_secret': None, 'recovery_codes': None}])
    for module in (accounts, activity, auth, sessions):
        monkeypatch.setattr(module, 'supabase', fake)
    monkeypatch.setattr(auth, 'record_sign_in', lambda *_: None)
    monkeypatch.setattr(sessions, 'revoke_token', lambda _: None)
    monkeypatch.setattr(second_step, '_used', {})
    return fake


@pytest.fixture
def second(database):
    """The account has a second step. Returns its secret and recovery codes."""
    made = second_step.create(TEST_USER_EMAIL)
    database.rows('profiles')[0].update(mfa_enabled=True, **made['stored'])
    return made['shown']


def prefer(database, **choices):
    database.rows('security_preferences').append({'user_id': TEST_USER_ID, **choices})


def log_in(client, password=PASSWORD, email=TEST_USER_EMAIL):
    return client.post('/api/auth/login', json={'email': email, 'password': password})


def with_google(client, access_token=None):
    return client.post('/api/auth/google', json={'access_token': access_token or token()})


def send_code(client, code, temp_token):
    return client.post('/api/auth/mfa/verify-login', json={'totp_code': code},
                       headers={'Authorization': f'Bearer {temp_token}'})


def outcome(answer):
    data = answer.get_json().get('data') or {}
    if answer.status_code != 200:
        return answer.status_code
    return 'code' if data.get('mfa_required') and 'access_token' not in data else 'in' if data.get('access_token') else data


class TestPassword:
    def test_the_right_one_opens_the_account(self, client, database, service):
        answer = log_in(client, email=TEST_USER_EMAIL.upper())
        assert outcome(answer) == 'in'
        assert answer.get_json()['data']['user']['email'] == TEST_USER_EMAIL
        assert service.asked == [('POST', 'token')]

    def test_a_wrong_one_does_not(self, client, database):
        answer = log_in(client, 'something else')
        assert (outcome(answer), answer.get_json()['message']) == (401, 'Invalid email or password')

    @pytest.mark.parametrize('sent', [{}, {'email': TEST_USER_EMAIL}, {'email': 'x', 'password': 'y'}])
    def test_both_fields_are_needed(self, client, database, sent):
        assert client.post('/api/auth/login', json=sent).status_code == 400

    @pytest.mark.parametrize('outage', [httpx.ConnectError('gone'), httpx.ReadTimeout('slow')])
    def test_an_outage_is_not_a_wrong_password(self, client, database, service, outage):
        service.outage = outage
        assert outcome(log_in(client)) == 503

    @pytest.mark.parametrize('status, shown', [(429, 429), (500, 503), (503, 503)])
    def test_the_reason_of_a_refusal_is_kept(self, client, database, service, status, shown):
        service.refusal = {'status_code': status}
        assert outcome(log_in(client)) == shown

    def test_the_account_is_the_one_supabase_named(self, client, database):
        # The profile still has an old address, and someone else uses this one now.
        database.rows('profiles')[0]['email'] = 'old@example.com'
        database.rows('profiles').append({**TEST_USER, 'id': NEW, 'display_name': 'Someone else'})
        assert log_in(client).get_json()['data']['user']['id'] == TEST_USER_ID


class TestCode:
    def ask(self, client):
        answer = log_in(client)
        assert outcome(answer) == 'code'
        return answer.get_json()['data']['temp_token']

    def test_the_password_alone_is_not_enough(self, client, app, database, second):
        temp_token = self.ask(client)
        with app.app_context():
            said = decode_token(temp_token)
        assert (said['sub'], said['purpose'], said['exp'] - said['iat']) == (TEST_USER_ID, 'mfa_login', 300)
        answer = client.get('/api/auth/me', headers={'Authorization': f'Bearer {temp_token}'})
        assert answer.status_code == 403

    def test_a_code_from_the_app_opens_the_account(self, client, database, second):
        assert outcome(send_code(client, pyotp.TOTP(second['secret']).now(), self.ask(client))) == 'in'

    def test_a_code_that_someone_saw_cannot_be_used_again(self, client, database, second):
        code = pyotp.TOTP(second['secret']).now()
        assert outcome(send_code(client, code, self.ask(client))) == 'in'
        assert outcome(send_code(client, f'{code[:3]} {code[3:]}', self.ask(client))) == 401

    def test_a_wrong_or_old_code_does_not(self, client, database, second):
        temp_token = self.ask(client)
        old = pyotp.TOTP(second['secret']).at(0)
        assert [outcome(send_code(client, code, temp_token)) for code in (old, 'ffffffffffff')] == [401, 401]

    def test_a_recovery_code_works_once(self, client, database, second):
        temp_token, code = self.ask(client), second['recovery_codes'][3]
        assert outcome(send_code(client, code, temp_token)) == 'in'
        assert len(database.rows('profiles')[0]['recovery_codes']) == 9
        assert outcome(send_code(client, code, temp_token)) == 401

    def test_an_ordinary_token_cannot_be_used(self, client, database, second, auth_headers):
        answer = client.post('/api/auth/mfa/verify-login', json={'totp_code': '123456'}, headers=auth_headers)
        assert answer.status_code == 403

    @pytest.mark.parametrize('broken', [{'mfa_secret': None}, {'mfa_secret': 'unreadable'}])
    def test_an_unreadable_secret_never_lets_anyone_in(self, client, database, second, broken):
        temp_token = self.ask(client)
        database.rows('profiles')[0].update(broken)
        answer = send_code(client, '123456', temp_token)
        assert answer.status_code == 503
        assert 'unreadable' not in answer.get_data(as_text=True)
        assert database.rows('profiles')[0]['mfa_enabled']
        assert [row['action'] for row in database.rows('activity_logs')] == ['mfa_verification_unavailable']

    def test_an_unreadable_recovery_code_never_lets_anyone_in(self, client, database, second):
        temp_token = self.ask(client)
        database.rows('profiles')[0]['recovery_codes'] = ['unreadable']
        assert send_code(client, second['recovery_codes'][0], temp_token).status_code == 503

    def test_guesses_count_for_the_account_not_the_address(self, app):
        with app.app_context():
            temp_token = auth.create_mfa_login_token(TEST_USER_ID)
        for address in ('203.0.113.5', '203.0.113.6'):
            with app.test_request_context('/api/auth/mfa/verify-login', method='POST', headers={
                    'Authorization': f'Bearer {temp_token}'}, environ_base={'REMOTE_ADDR': address}):
                assert auth.account_of_code() == f'code:{TEST_USER_ID}'
        with app.test_request_context('/api/auth/mfa/verify-login', method='POST'):
            assert auth.account_of_code().startswith('code:')


class TestGoogle:
    def test_it_opens_the_account(self, client, database, service):
        assert outcome(with_google(client)) == 'in'
        assert service.asked == [('GET', 'user')]

    def test_no_code_after_google_unless_the_person_wants_it(self, client, database, second):
        assert outcome(with_google(client)) == 'in'
        prefer(database, google_second_step=True)
        assert outcome(with_google(client)) == 'code'

    @pytest.mark.parametrize('disguise', [
        token(methods=['password']), token(methods=['password', 'oauth']), token(methods=[]),
        token(methods=['otp']), token(providers=['email']), token(providers=['github']),
    ])
    def test_a_password_in_disguise_still_needs_the_code(self, client, database, second, disguise):
        assert outcome(with_google(client, disguise)) == 'code'

    @pytest.mark.parametrize('made_up', ['not a token at all', 'a.b.c.d.e.f.g', 'head.W10.signature'])
    def test_made_up_tokens_are_refused(self, client, database, made_up):
        assert outcome(with_google(client, made_up)) == 401

    def test_a_token_only_opens_the_account_supabase_names(self, client, database, monkeypatch):
        monkeypatch.setattr(accounts, 'owner_of', lambda _: {'id': NEW, 'email': 'new@example.com'})
        assert with_google(client).get_json()['data']['user']['id'] == NEW

    def test_the_first_time_makes_a_profile(self, client, database):
        answer = with_google(client, token(sub=NEW))
        assert answer.get_json()['data']['user']['display_name'] == 'New Person'
        assert len(database.rows('profiles')) == 2

    def test_an_outage_is_not_a_refusal(self, client, database, service):
        service.outage = httpx.ConnectError('gone')
        assert outcome(with_google(client)) == 503


@pytest.mark.parametrize('way_in', [log_in, with_google])
def test_the_allowlist_covers_every_way_in(client, database, way_in):
    prefer(database, ip_whitelist_enabled=True)
    database.rows('ip_whitelist').append({'user_id': TEST_USER_ID, 'cidr_range': '203.0.113.0/24'})
    assert outcome(way_in(client)) == 403
    assert [row['details'] for row in database.rows('audit_logs')] == [{'reason': 'allowlist'}]
    database.rows('ip_whitelist').append({'user_id': TEST_USER_ID, 'cidr_range': '127.0.0.1/32'})
    assert outcome(way_in(client)) == 'in'


def test_an_allowed_network_can_be_left_before_the_code(client, app, database, second):
    prefer(database, ip_whitelist_enabled=True)
    with app.app_context():
        temp_token = create_access_token(TEST_USER_ID, additional_claims={'purpose': 'mfa_login'})
    assert send_code(client, pyotp.TOTP(second['secret']).now(), temp_token).status_code == 403


class TestReset:
    def reset(self, client, access_token=None, password=PASSWORD):
        return client.post('/api/auth/reset-password', json={
            'access_token': access_token or token(methods=['recovery']), 'password': password})

    def test_a_new_password_signs_out_every_device(self, client, database, service):
        database.rows('user_sessions').append({'id': 'a', **WAITING})
        assert outcome(self.reset(client)) != 500
        assert service.asked == [('PUT', 'user')]
        assert database.rows('user_sessions')[0]['is_revoked']
        assert [row['action'] for row in database.rows('audit_logs')] == ['password_reset']

    def test_an_old_link_changes_nothing(self, client, database):
        database.rows('user_sessions').append({'id': 'a', **WAITING})
        answer = self.reset(client, 'a link from last week')
        assert (answer.status_code, answer.get_json()['message']) == (401, 'This link has expired. Ask for a new one.')
        assert not database.rows('user_sessions')[0]['is_revoked']

    def test_the_reason_for_an_unsuitable_password_is_shown(self, client, database, service):
        service.refusal = {'status_code': 422, 'json': {'msg': 'New password should be different from the old password.'}}
        answer = self.reset(client)
        assert (answer.status_code, 'different' in answer.get_json()['message']) == (400, True)
        assert self.reset(client, password='short').status_code == 400

    def test_the_email_leads_to_the_page_for_it(self, client, database, app, monkeypatch):
        from unittest.mock import MagicMock
        database.auth = MagicMock()
        monkeypatch.setitem(app.config, 'FRONTEND_URL', 'https://app.test/')
        assert client.post('/api/auth/forgot-password', json={'email': 'Me@Example.com'}).status_code == 200
        database.auth.reset_password_for_email.assert_called_once_with(
            'me@example.com', {'redirect_to': 'https://app.test/reset-password'})

        error = Exception('slow down')
        error.status = 429
        database.auth.reset_password_for_email.side_effect = error
        assert client.post('/api/auth/forgot-password', json={'email': 'me@example.com'}).status_code == 429
