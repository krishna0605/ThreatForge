"""Integration Tests — Auth API Endpoints"""
import pytest
from unittest.mock import MagicMock, patch
from supabase import AuthApiError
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


class TestLogin:
    """Tests for POST /api/auth/login"""

    @patch('app.api.auth.user_auth')
    @patch('app.api.auth.supabase')
    def test_login_success(self, mock_sb, mock_user_auth, client):
        mock_auth = MagicMock()
        mock_user = MagicMock(id=TEST_USER_ID, email=TEST_USER_EMAIL)
        mock_auth.sign_in_with_password.return_value = MagicMock(user=mock_user)
        mock_user_auth.return_value = mock_auth
        user_data = TEST_USER.copy()
        user_data['mfa_enabled'] = False
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[user_data])
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        response = client.post('/api/auth/login', json={
            'email': TEST_USER_EMAIL,
            'password': 'SecurePass123!',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']
        assert 'user' in data['data']
        # Signing in on the shared client would change who its queries run as.
        mock_sb.auth.sign_in_with_password.assert_not_called()

    def test_login_missing_fields(self, client):
        response = client.post('/api/auth/login', json={})
        assert response.status_code == 400

    @patch('app.api.auth.supabase')
    def test_sign_in_record_saves_session_and_activity(self, mock_sb):
        from app.api.auth import record_sign_in
        # A failed first insert must not lose the second one.
        mock_sb.table.return_value.insert.return_value.execute.side_effect = [Exception('down'), MagicMock()]
        record_sign_in(TEST_USER_ID, 'session-id', 'login', {'browser': 'Firefox', 'os': 'Linux'}, '203.0.113.5')
        assert [call.args[0] for call in mock_sb.table.call_args_list] == ['user_sessions', 'activity_logs']

    @patch('app.api.auth.user_auth')
    @patch('app.api.auth.supabase')
    def test_login_wrong_password(self, mock_sb, mock_user_auth, client):
        mock_user_auth.return_value.sign_in_with_password.side_effect = AuthApiError(
            'Invalid login credentials', 400, 'invalid_credentials')
        response = client.post('/api/auth/login', json={
            'email': 'test@example.com',
            'password': 'wrongpass123',
        })
        assert response.status_code == 401

    @pytest.mark.parametrize('error', [
        ConnectionError('no route'),
        AuthApiError('Internal error', 500, None),
    ])
    @patch('app.api.auth.user_auth')
    def test_login_outage_is_not_a_wrong_password(self, mock_user_auth, error, client):
        mock_user_auth.return_value.sign_in_with_password.side_effect = error
        response = client.post('/api/auth/login', json={
            'email': 'test@example.com',
            'password': 'SecurePass123!',
        })
        assert response.status_code == 503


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


class TestLoginMFA:
    """Tests for POST /api/auth/login with MFA enabled."""

    @patch('app.api.auth.user_auth')
    @patch('app.api.auth.supabase')
    def test_login_mfa_required_returns_temp_token(self, mock_sb, mock_user_auth, client, app):
        """When user has MFA enabled, login should return mfa_required + temp_token."""
        mock_auth = MagicMock()
        mock_user = MagicMock(id=TEST_USER_ID, email=TEST_USER_EMAIL)
        mock_auth.sign_in_with_password.return_value = MagicMock(user=mock_user)
        mock_user_auth.return_value = mock_auth
        
        mfa_user = TEST_USER.copy()
        mfa_user['mfa_enabled'] = True
        mfa_user['mfa_secret'] = 'encrypted_secret'
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[mfa_user])

        response = client.post('/api/auth/login', json={
            'email': TEST_USER_EMAIL,
            'password': 'SecurePass123!',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert data['data']['mfa_required'] is True
        assert 'temp_token' in data['data']
        # Should NOT have full tokens
        assert 'access_token' not in data['data']
        from flask_jwt_extended import decode_token
        with app.app_context():
            claims = decode_token(data['data']['temp_token'])
        assert claims['sub'] == TEST_USER_ID
        assert claims['purpose'] == 'mfa_login'
        assert claims['exp'] - claims['iat'] == 300

    @patch('app.api.auth.user_auth')
    @patch('app.api.auth.supabase')
    def test_login_no_mfa_returns_tokens(self, mock_sb, mock_user_auth, client):
        """When user has MFA disabled, login should return full tokens directly."""
        mock_auth = MagicMock()
        mock_user = MagicMock(id=TEST_USER_ID, email=TEST_USER_EMAIL)
        mock_auth.sign_in_with_password.return_value = MagicMock(user=mock_user)
        mock_user_auth.return_value = mock_auth
        
        user_data = TEST_USER.copy()
        user_data['mfa_enabled'] = False
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[user_data])
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        response = client.post('/api/auth/login', json={
            'email': TEST_USER_EMAIL,
            'password': 'SecurePass123!',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']
        assert 'user' in data['data']
        assert 'mfa_required' not in data['data']


class TestMFAVerifyLogin:
    """Tests for POST /api/auth/mfa/verify-login."""

    @staticmethod
    def mfa_token(app):
        from flask_jwt_extended import create_access_token
        with app.app_context():
            return create_access_token(
                identity=TEST_USER_ID,
                additional_claims={'purpose': 'mfa_login'},
            )

    @staticmethod
    def mfa_user(secret='encrypted_secret', recovery_codes=None):
        user = MagicMock()
        user.id = TEST_USER_ID
        user.email = TEST_USER_EMAIL
        user.display_name = 'Test User'
        user.role = 'analyst'
        user.avatar_url = None
        user.mfa_enabled = True
        user.mfa_secret = secret
        user.recovery_codes = recovery_codes
        return user

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_verify_login_valid_totp(self, mock_sb, mock_get_user, mock_decrypt, client, app):
        """Valid TOTP code should issue full tokens."""
        import pyotp
        secret = pyotp.random_base32()
        valid_code = pyotp.TOTP(secret).now()
        mock_decrypt.return_value = secret
        mock_get_user.return_value = self.mfa_user()
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': valid_code},
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']
        assert 'user' in data['data']

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_verify_login_invalid_totp(self, mock_sb, mock_get_user, mock_decrypt, client, app):
        """Invalid TOTP code should return 401."""
        import pyotp
        secret = pyotp.random_base32()
        mock_decrypt.return_value = secret
        mock_get_user.return_value = self.mfa_user()

        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': '000000'},
        )
        assert response.status_code == 401

    def test_verify_login_rejects_regular_token(self, client, auth_headers):
        """A regular access token should be rejected with 403."""
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers=auth_headers,
            json={'totp_code': '123456'},
        )
        assert response.status_code == 403
        data = response.get_json()
        assert data['status'] == 'error'

    def test_mfa_token_cannot_access_regular_protected_endpoint(self, client, app):
        response = client.get(
            '/api/auth/me',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
        )
        assert response.status_code == 403
        assert response.get_json()['message'] == 'Token is not valid for this endpoint'

    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_missing_secret_returns_503_without_profile_update(
        self, mock_sb, mock_get_user, client, app
    ):
        mock_get_user.return_value = self.mfa_user(secret=None)
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': '123456'},
        )
        assert response.status_code == 503
        assert 'access_token' not in response.get_json()
        mock_sb.table.return_value.update.assert_not_called()

    @pytest.mark.parametrize('decrypt_result', [None, ''])
    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_empty_decryption_returns_503_and_preserves_mfa(
        self, mock_sb, mock_get_user, mock_decrypt, decrypt_result, client, app
    ):
        mock_get_user.return_value = self.mfa_user()
        mock_decrypt.return_value = decrypt_result
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': '123456'},
        )
        assert response.status_code == 503
        mock_sb.table.return_value.update.assert_not_called()

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_decryption_exception_returns_503_and_preserves_mfa(
        self, mock_sb, mock_get_user, mock_decrypt, client, app
    ):
        from app.utils.crypto import CryptoDecryptionError
        mock_get_user.return_value = self.mfa_user()
        mock_decrypt.side_effect = CryptoDecryptionError('invalid ciphertext')
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': '123456'},
        )
        assert response.status_code == 503
        body = response.get_json()
        assert 'access_token' not in str(body)
        assert 'ciphertext' not in str(body)
        mock_sb.table.return_value.update.assert_not_called()

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_recovery_code_succeeds_once_and_is_removed(
        self, mock_sb, mock_get_user, mock_decrypt, client, app
    ):
        import pyotp
        recovery_code = 'a1b2c3d4e5f6'
        mock_get_user.return_value = self.mfa_user(
            recovery_codes=['encrypted-used', 'encrypted-remaining'],
        )
        mock_decrypt.side_effect = [
            pyotp.random_base32(),
            recovery_code,
            'feedfacecafe',
        ]
        update_execute = (
            mock_sb.table.return_value.update.return_value.eq.return_value.execute
        )
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': recovery_code},
        )
        assert response.status_code == 200
        update_execute.assert_called_once()
        update_payload = mock_sb.table.return_value.update.call_args.args[0]
        assert update_payload == {'recovery_codes': ['encrypted-remaining']}

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_used_recovery_code_cannot_be_reused(
        self, mock_sb, mock_get_user, mock_decrypt, client, app
    ):
        import pyotp
        used_recovery_code = 'a1b2c3d4e5f6'
        mock_get_user.return_value = self.mfa_user(
            recovery_codes=['encrypted-remaining'],
        )
        mock_decrypt.side_effect = [
            pyotp.random_base32(),
            'feedfacecafe',
        ]
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': used_recovery_code},
        )
        assert response.status_code == 401
        mock_sb.table.return_value.update.assert_not_called()

    @patch('app.services.second_step.decrypt_data')
    @patch('app.api.auth.get_user_by_id')
    @patch('app.api.auth.supabase')
    def test_recovery_code_decryption_failure_returns_503(
        self, mock_sb, mock_get_user, mock_decrypt, client, app
    ):
        import pyotp
        from app.utils.crypto import CryptoDecryptionError
        mock_get_user.return_value = self.mfa_user(
            recovery_codes=['encrypted-recovery'],
        )
        mock_decrypt.side_effect = [
            pyotp.random_base32(),
            CryptoDecryptionError('recovery failure'),
        ]
        response = client.post(
            '/api/auth/mfa/verify-login',
            headers={'Authorization': f'Bearer {self.mfa_token(app)}'},
            json={'totp_code': 'a1b2c3d4e5f6'},
        )
        assert response.status_code == 503
        mock_sb.table.return_value.update.assert_not_called()


class TestGoogleAuthMFA:
    """Tests for POST /api/auth/google with MFA cross-check."""

    @patch('app.api.auth.supabase')
    def test_google_auth_mfa_required(self, mock_sb, client):
        """Google login with MFA-enabled profile should return mfa_required + temp_token."""
        mock_auth = MagicMock()
        mock_auth_user = MagicMock()
        mock_auth_user.id = TEST_USER_ID
        mock_auth_user.email = TEST_USER_EMAIL
        mock_auth_user.user_metadata = {'full_name': 'Test User'}
        mock_auth.get_user.return_value = MagicMock(user=mock_auth_user)
        mock_sb.auth = mock_auth

        mfa_user = TEST_USER.copy()
        mfa_user['mfa_enabled'] = True
        mfa_user['mfa_secret'] = 'encrypted_secret'
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[mfa_user])

        response = client.post('/api/auth/google', json={
            'access_token': 'valid-supabase-token-12345',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert data['data']['mfa_required'] is True
        assert 'temp_token' in data['data']

    @patch('app.api.auth.supabase')
    def test_google_auth_no_mfa(self, mock_sb, client):
        """Google login without MFA should return full tokens."""
        mock_auth = MagicMock()
        mock_auth_user = MagicMock()
        mock_auth_user.id = TEST_USER_ID
        mock_auth_user.email = TEST_USER_EMAIL
        mock_auth_user.user_metadata = {'full_name': 'Test User'}
        mock_auth.get_user.return_value = MagicMock(user=mock_auth_user)
        mock_sb.auth = mock_auth

        user_data = TEST_USER.copy()
        user_data['mfa_enabled'] = False
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[user_data])
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        response = client.post('/api/auth/google', json={
            'access_token': 'valid-supabase-token-12345',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']
        assert 'user' in data['data']

    @patch('app.api.auth.supabase')
    def test_google_auth_new_user_no_mfa(self, mock_sb, client):
        """First-time Google login creates profile with MFA disabled."""
        mock_auth = MagicMock()
        mock_auth_user = MagicMock()
        mock_auth_user.id = TEST_USER_ID
        mock_auth_user.email = TEST_USER_EMAIL
        mock_auth_user.user_metadata = {'full_name': 'New Google User', 'avatar_url': 'https://example.com/photo.jpg'}
        mock_auth.get_user.return_value = MagicMock(user=mock_auth_user)
        mock_sb.auth = mock_auth

        # First call: profile not found (empty data)
        # Second call (after insert): profile found
        mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = \
            MagicMock(data=[])
        mock_sb.table.return_value.insert.return_value.execute.return_value = MagicMock()

        response = client.post('/api/auth/google', json={
            'access_token': 'valid-supabase-token-12345',
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert 'access_token' in data['data']

