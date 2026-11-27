"""Integration Tests — Auth API Endpoints"""
from unittest.mock import MagicMock, patch
from tests.conftest import TEST_USER, TEST_USER_ID, TEST_USER_EMAIL


class TestSignup:
    """Tests for POST /api/auth/signup"""

    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.get_user_by_email')
    @patch('app.api.auth.user_auth')
    @patch('app.api.auth.supabase')
    def test_signup_success(self, mock_sb, mock_user_auth, mock_get_email, mock_get_id, client):
        # get_user_by_email returns None (user doesn't exist yet)
        mock_get_email.return_value = None

        # supabase.auth.sign_up returns a user
        mock_auth = MagicMock()
        mock_auth.sign_up.return_value = MagicMock(
            user=MagicMock(id=TEST_USER_ID, email=TEST_USER_EMAIL)
        )
        mock_user_auth.return_value = mock_auth

        # .update() and .insert() calls succeed
        mock_sb.table.return_value.update.return_value.eq.return_value.execute.return_value = MagicMock()
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        # get_user_by_id returns a User-like object
        mock_user = MagicMock()
        mock_user.id = TEST_USER_ID
        mock_user.email = TEST_USER_EMAIL
        mock_user.display_name = 'New User'
        mock_user.role = 'analyst'
        mock_user.avatar_url = None
        mock_user.mfa_enabled = False
        mock_get_id.return_value = mock_user

        response = client.post('/api/auth/signup', json={
            'display_name': 'New User',
            'email': 'new@example.com',
            'password': 'SecurePass123!',
        })
        assert response.status_code in (200, 201)
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']

    def test_signup_missing_email(self, client):
        response = client.post('/api/auth/signup', json={
            'password': 'SecurePass123!',
        })
        assert response.status_code == 400

    def test_signup_missing_password(self, client):
        response = client.post('/api/auth/signup', json={
            'email': 'test@example.com',
        })
        assert response.status_code == 400

    def test_signup_short_password(self, client):
        response = client.post('/api/auth/signup', json={
            'email': 'test@example.com',
            'password': 'short',
        })
        assert response.status_code == 400


class TestGetMe:
    """Tests for GET /api/auth/me"""

    def test_get_me_unauthenticated(self, client):
        response = client.get('/api/auth/me')
        assert response.status_code == 401

    @patch('app.api.auth.supabase')
    def test_get_me_authenticated(self, mock_sb, client, auth_headers):
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[TEST_USER])
        response = client.get('/api/auth/me', headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert data['data']['id'] == TEST_USER_ID


class TestLogout:
    """Tests for POST /api/auth/logout"""

    @patch('app.api.auth.supabase')
    def test_logout_success(self, mock_sb, client, auth_headers):
        mock_sb.table.return_value.update.return_value.eq.return_value.execute.return_value = MagicMock()
        response = client.post('/api/auth/logout', headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        mock_sb.auth.sign_out.assert_not_called()


class TestRefresh:
    """Tests for POST /api/auth/refresh"""

    def test_refresh_with_valid_token(self, client, refresh_headers):
        response = client.post('/api/auth/refresh', headers=refresh_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']

    def test_refresh_without_token(self, client):
        response = client.post('/api/auth/refresh')
        assert response.status_code == 401


class TestSessionLifetime:
    """Both tokens of a sign-in belong to one session and end with it."""

    @staticmethod
    def sign_in(app):
        from app.api.auth import start_session
        user = MagicMock(id=TEST_USER_ID, email=TEST_USER_EMAIL, display_name='A', role='analyst',
                         avatar_url=None, mfa_enabled=False)
        with app.test_request_context(), patch('app.api.auth.record_sign_in') as record:
            tokens = start_session(user, 'login_google')
        return tokens, record

    @staticmethod
    def bearer(token):
        return {'Authorization': f'Bearer {token}'}

    def test_every_sign_in_is_recorded_under_its_session(self, app):
        from flask_jwt_extended import decode_token
        tokens, record = self.sign_in(app)
        with app.app_context():
            session = decode_token(tokens['access_token'])['sid']
            assert decode_token(tokens['refresh_token'])['sid'] == session
        assert record.call_args.args[:3] == (TEST_USER_ID, session, 'login_google')

    def test_refreshed_token_stays_in_the_session(self, app, client):
        from flask_jwt_extended import decode_token
        tokens, _ = self.sign_in(app)
        response = client.post('/api/auth/refresh', headers=self.bearer(tokens['refresh_token']))
        renewed = response.get_json()['data']['access_token']
        with app.app_context():
            assert decode_token(renewed)['sid'] == decode_token(tokens['access_token'])['sid']

    @patch('app.api.auth.supabase')
    def test_logout_ends_the_refresh_token_too(self, mock_sb, app, client):
        tokens, _ = self.sign_in(app)
        assert client.post('/api/auth/logout', headers=self.bearer(tokens['access_token'])).status_code == 200
        mock_sb.table.return_value.update.assert_called_once_with({'is_revoked': True})
        for token, path in ((tokens['refresh_token'], '/api/auth/refresh'), (tokens['access_token'], '/api/auth/logout')):
            assert client.post(path, headers=self.bearer(token)).status_code == 401

    @patch('app.api.auth.supabase')
    def test_sign_in_record_saves_session_and_activity(self, mock_sb):
        from app.api.auth import record_sign_in
        # A failed first insert must not lose the second one.
        mock_sb.table.return_value.insert.return_value.execute.side_effect = [Exception('down'), MagicMock()]
        record_sign_in(TEST_USER_ID, 'session-id', 'login', {'browser': 'Firefox', 'os': 'Linux'}, '203.0.113.5')
        assert [call.args[0] for call in mock_sb.table.call_args_list] == ['user_sessions', 'activity_logs']
